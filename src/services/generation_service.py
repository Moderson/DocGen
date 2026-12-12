"""Генерация документа: валидация, проверка шаблона, рендер, сохранение, история, обработка ошибок."""
import logging
import os
import shutil
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from src.infrastructure.pdf_converter import PdfError, PdfTimeout, PdfUnavailable, convert_to_pdf
from src.infrastructure.renderer import render_docx
from src.infrastructure.repository import Repository
from src.models import GenerationRecord
from src.services import template_registry, validation_service
from src.services.formatting import build_context, ddmmyyyy_to_iso, to_decimal

log = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    ok: bool
    message: str = ""
    path: Path | None = None
    record_id: int | None = None
    errors: dict[str, str] = field(default_factory=dict)


def _safe_stem(doc_number: str, doc_date_iso: str) -> str:
    """Имя файла без опасных символов: '/' и '\\' заменяются, '..' удаляется."""
    cleaned = doc_number.replace("/", "_").replace("\\", "_").replace("..", "")
    return f"{cleaned}_{doc_date_iso}"


def _unique_path(path: Path) -> Path:
    """Если файл уже есть, добавляет суффикс, чтобы не затереть прежний документ."""
    if not path.exists():
        return path
    return path.with_name(f"{path.stem}_{uuid.uuid4().hex[:6]}{path.suffix}")


class GenerationService:
    def __init__(self, repo: Repository, templates_dir: Path, output_dir: Path,
                 operator: str, pdf_timeout: int = 60, exchange=None):
        self.repo = repo
        self.exchange = exchange
        self.templates_dir = templates_dir
        self.output_dir = output_dir
        self.operator = operator
        self.pdf_timeout = pdf_timeout

    def generate(self, template_id: str, values: dict[str, str], fmt: str,
                 now: datetime | None = None) -> GenerationResult:
        now = now or datetime.now()

        # 1. Пустые и неверные данные: файл не создаётся, запись в историю не добавляется.
        errors = validation_service.validate(values)
        if errors:
            return GenerationResult(ok=False, message="Исправьте отмеченные поля", errors=errors)

        values = {**values, "amount": str(to_decimal(values["amount"]))}
        doc_date_iso = ddmmyyyy_to_iso(values["doc_date"])
        base = GenerationRecord(template_id=template_id, doc_number=values["doc_number"].strip(),
                                doc_date=doc_date_iso, created_at=now.isoformat(timespec="seconds"),
                                operator=self.operator, output_format=fmt, status="ok")

        # 2. Проверка шаблона: есть в реестре, файл на месте, не изменён.
        problem = self._check_template(template_id)
        if problem:
            return self._fail(base, values, problem)

        # 3. Рендер во временный файл, затем перенос в итоговое имя.
        template = self.repo.get_template(template_id)
        template_path = self.templates_dir / template.file_name
        stem = _safe_stem(values["doc_number"].strip(), doc_date_iso)
        tmp_docx = self.output_dir / f".tmp_{uuid.uuid4().hex}.docx"
        final = None
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            render_docx(template_path, build_context(values), tmp_docx)
            if fmt == "pdf":
                final = _unique_path(self.output_dir / f"{stem}.pdf")
                convert_to_pdf(tmp_docx, final, timeout=self.pdf_timeout)
            else:
                final = _unique_path(self.output_dir / f"{stem}.docx")
                os.replace(tmp_docx, final)
        except PdfUnavailable:
            return self._fail(base, values, "LibreOffice не найден: PDF недоступен, выберите DOCX")
        except PdfTimeout:
            return self._fail(base, values, "Таймаут конвертации в PDF")
        except PdfError as exc:
            log.error("Ошибка PDF: %s", exc)
            return self._fail(base, values, "Ошибка конвертации в PDF")
        except (FileExistsError, NotADirectoryError):
            # D-02: папка вывода указана файлом, а не папкой. Причина без стека в логе.
            log.error("Папка вывода указана неверно: %s", self.output_dir)
            return self._fail(base, values, "Папка вывода указана неверно: это файл, а не папка")
        except PermissionError:
            log.error("Нет доступа к папке вывода: %s", self.output_dir)
            return self._fail(base, values, "Нет доступа к папке вывода")
        except Exception:
            log.exception("Непредвиденная ошибка генерации")
            return self._fail(base, values, "Ошибка формирования документа")
        finally:
            if tmp_docx.exists():
                tmp_docx.unlink()

        # 4. Запись в историю. Если база недоступна, файл уже создан: сообщаем об этом.
        rec = GenerationRecord(**{**base.__dict__, "output_path": str(final), "id": None})
        try:
            gen_id = self.repo.create_generation(rec, values)
        except sqlite3.Error:
            log.exception("Не удалось записать историю")
            return GenerationResult(ok=True, path=final,
                                    message="Документ создан, но запись в историю не сохранена")
        # 5. Обмен с внешней системой. Сбой обмена не отменяет документ, он пишется в лог.
        if self.exchange is not None:
            rec.id = gen_id
            try:
                self.exchange.write_generation(rec, values)
            except OSError:
                log.exception("Не удалось записать файл обмена для генерации %s", gen_id)
        return GenerationResult(ok=True, path=final, record_id=gen_id, message="Документ создан")

    def _check_template(self, template_id: str) -> str | None:
        template = self.repo.get_template(template_id)
        if template is None:
            return "Шаблон не найден в реестре"
        path = self.templates_dir / template.file_name
        if not path.exists():
            return "Файл шаблона отсутствует"
        if template_registry.sha256_of(path) != template.sha256:
            return "Шаблон изменён: контрольная сумма не совпадает"
        return None

    def _fail(self, base: GenerationRecord, values: dict[str, str], message: str) -> GenerationResult:
        """Фиксирует неудачную генерацию в истории со статусом error."""
        rec = GenerationRecord(**{**base.__dict__, "status": "error", "error_message": message,
                                  "output_path": None, "id": None})
        record_id = None
        try:
            record_id = self.repo.create_generation(rec, values)
        except sqlite3.Error:
            log.exception("Не удалось записать ошибку в историю")
        return GenerationResult(ok=False, message=message, record_id=record_id)
