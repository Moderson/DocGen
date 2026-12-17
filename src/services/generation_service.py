"""Генерация документа: валидация, проверка шаблона, файл, история, обмен, обработка ошибок."""
import logging
import os
import sqlite3
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from src.infrastructure.pdf_converter import PdfError, PdfTimeout, PdfUnavailable, convert_to_pdf
from src.infrastructure.renderer import render_docx
from src.infrastructure.repository import Repository
from src.models import GenerationRecord, Template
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


class _ProductionError(Exception):
    """Файл не сформирован. Текст сообщения — для пользователя."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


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
        self.templates_dir = templates_dir
        self.output_dir = output_dir
        self.operator = operator
        self.pdf_timeout = pdf_timeout
        self.exchange = exchange

    def generate(self, template_id: str, values: dict[str, str], fmt: str,
                 now: datetime | None = None) -> GenerationResult:
        now = now or datetime.now()

        # Ошибки ввода: файл не создаётся, запись в историю не добавляется.
        errors = validation_service.validate(values)
        if errors:
            return GenerationResult(ok=False, message="Исправьте отмеченные поля", errors=errors)

        values = {**values, "amount": str(to_decimal(values["amount"]))}
        base = GenerationRecord(
            template_id=template_id, doc_number=values["doc_number"].strip(),
            doc_date=ddmmyyyy_to_iso(values["doc_date"]), created_at=now.isoformat(timespec="seconds"),
            operator=self.operator, output_format=fmt, status="ok")

        template, problem = self._check_template(template_id)
        if problem:
            return self._fail(base, values, problem)
        try:
            final = self._produce_file(template, values, fmt, base.doc_date)
        except _ProductionError as exc:
            return self._fail(base, values, exc.message)
        return self._save_success(base, values, final)

    # --- шаги генерации ---

    def _check_template(self, template_id: str) -> tuple[Template | None, str | None]:
        """Шаблон есть в реестре, файл на месте и не изменён. Возвращает (шаблон, ошибка)."""
        template = self.repo.get_template(template_id)
        if template is None:
            return None, "Шаблон не найден в реестре"
        path = self.templates_dir / template.file_name
        if not path.exists():
            return None, "Файл шаблона отсутствует"
        if template_registry.sha256_of(path) != template.sha256:
            return None, "Шаблон изменён: контрольная сумма не совпадает"
        return template, None

    def _produce_file(self, template: Template, values: dict[str, str], fmt: str,
                      doc_date_iso: str) -> Path:
        """Рендер во временный файл, затем итоговый файл. Временный файл удаляется всегда."""
        stem = _safe_stem(values["doc_number"].strip(), doc_date_iso)
        tmp_docx = self.output_dir / f".tmp_{uuid.uuid4().hex}.docx"
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            render_docx(self.templates_dir / template.file_name, build_context(values), tmp_docx)
            if fmt == "pdf":
                final = _unique_path(self.output_dir / f"{stem}.pdf")
                convert_to_pdf(tmp_docx, final, timeout=self.pdf_timeout)
            else:
                final = _unique_path(self.output_dir / f"{stem}.docx")
                os.replace(tmp_docx, final)
            return final
        except PdfUnavailable as exc:
            raise _ProductionError("LibreOffice не найден: PDF недоступен, выберите DOCX") from exc
        except PdfTimeout as exc:
            raise _ProductionError("Таймаут конвертации в PDF") from exc
        except PdfError as exc:
            log.error("Ошибка PDF: %s", exc)
            raise _ProductionError("Ошибка конвертации в PDF") from exc
        except (FileExistsError, NotADirectoryError) as exc:
            # D-02: папка вывода указана файлом, а не папкой. Причина без стека в логе.
            log.error("Папка вывода указана неверно: %s", self.output_dir)
            raise _ProductionError("Папка вывода указана неверно: это файл, а не папка") from exc
        except PermissionError as exc:
            log.error("Нет доступа к папке вывода: %s", self.output_dir)
            raise _ProductionError("Нет доступа к папке вывода") from exc
        except Exception as exc:
            log.exception("Непредвиденная ошибка генерации")
            raise _ProductionError("Ошибка формирования документа") from exc
        finally:
            if tmp_docx.exists():
                tmp_docx.unlink()

    def _save_success(self, base: GenerationRecord, values: dict[str, str], final: Path) -> GenerationResult:
        """Запись в историю и обмен. Сбой истории сообщаем, сбой обмена только логируем."""
        rec = replace(base, output_path=str(final), id=None)
        try:
            gen_id = self.repo.create_generation(rec, values)
        except sqlite3.Error:
            log.exception("Не удалось записать историю")
            return GenerationResult(ok=True, path=final,
                                    message="Документ создан, но запись в историю не сохранена")
        self._notify_exchange(replace(rec, id=gen_id), values)
        return GenerationResult(ok=True, path=final, record_id=gen_id, message="Документ создан")

    def _notify_exchange(self, rec: GenerationRecord, values: dict[str, str]) -> None:
        if self.exchange is None:
            return
        try:
            self.exchange.write_generation(rec, values)
        except OSError:
            log.exception("Не удалось записать файл обмена для генерации %s", rec.id)

    def _fail(self, base: GenerationRecord, values: dict[str, str], message: str) -> GenerationResult:
        """Фиксирует неудачную генерацию в истории со статусом error."""
        rec = replace(base, status="error", error_message=message, output_path=None, id=None)
        record_id = None
        try:
            record_id = self.repo.create_generation(rec, values)
        except sqlite3.Error:
            log.exception("Не удалось записать ошибку в историю")
        return GenerationResult(ok=False, message=message, record_id=record_id)
