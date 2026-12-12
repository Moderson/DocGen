"""Интеграционные тесты генерации (день 8): шаблоны, файлы, история, ошибки."""
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest
from docx import Document

from src import config
from src.infrastructure import pdf_converter, renderer
from src.infrastructure.repository import Repository
from src.models import Template
from src.services import template_registry
from src.services.generation_service import GenerationService


def _writable_copy(src, dst):
    """Копия шаблонов с правом записи: исходная папка может быть защищена на чтение (день 11)."""
    shutil.copytree(src, dst)
    for f in dst.iterdir():
        f.chmod(0o644)

VALUES = {
    "doc_number": "Д-2026/015", "doc_date": "26.11.2026", "customer_name": "Иванов И.И.",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Ремонт ноутбука",
    "amount": "15000,50", "deadline": "05.12.2026", "address": "",
}
NOW = datetime(2026, 11, 26, 10, 0, 0)


@pytest.fixture
def env(tmp_path):
    templates = tmp_path / "templates"
    _writable_copy(config.TEMPLATES_DIR, templates)
    repo = Repository(tmp_path / "app.db")
    template_registry.seed(repo, templates)
    out = tmp_path / "output"
    service = GenerationService(repo, templates, out, operator="tester")
    yield service, repo, templates, out
    repo.close()


def _docx_text(path: Path) -> str:
    return "\n".join(p.text for p in Document(path).paragraphs)


def test_docx_generated_with_correct_data(env):
    service, repo, _, out = env
    result = service.generate("contract_repair", VALUES, "docx", now=NOW)
    assert result.ok and result.path.exists() and result.record_id is not None
    text = _docx_text(result.path)
    assert "ДОГОВОР № Д-2026/015 от 26.11.2026" in text
    assert "Сумма: 15 000,50 руб." in text
    assert "Адрес объекта: —." in text
    rec, values = repo.get_generation(result.record_id)
    assert rec.status == "ok" and rec.output_path == str(result.path)
    assert values["amount"] == "15000.50"


def test_validation_error_creates_no_file_and_no_history(env):
    service, repo, _, out = env
    result = service.generate("contract_repair", {**VALUES, "inn_customer": ""}, "docx", now=NOW)
    assert not result.ok and "inn_customer" in result.errors
    assert not out.exists() or not any(out.iterdir())
    assert repo.list_generations() == []


def test_unknown_template_is_not_written_to_history(env):
    service, repo, _, _ = env
    result = service.generate("no_such_template", VALUES, "docx", now=NOW)
    assert not result.ok and result.message == "Шаблон не найден в реестре"
    # История ссылается на таблицу template (внешний ключ), поэтому запись не создаётся.
    assert result.record_id is None
    assert repo.list_generations() == []


def test_modified_template_is_rejected(env):
    service, repo, templates, _ = env
    (templates / "contract_repair.docx").write_bytes(b"changed")
    result = service.generate("contract_repair", VALUES, "docx", now=NOW)
    assert not result.ok and "контрольная сумма" in result.message


def test_missing_template_file_is_rejected(env):
    service, repo, templates, _ = env
    (templates / "act_repair.docx").unlink()
    result = service.generate("act_repair", VALUES, "docx", now=NOW)
    assert not result.ok and result.message == "Файл шаблона отсутствует"


def test_permission_error_is_recorded_and_no_temp_left(env, monkeypatch):
    service, repo, _, out = env

    def deny(*args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr("src.services.generation_service.render_docx", deny)
    result = service.generate("contract_repair", VALUES, "docx", now=NOW)
    assert not result.ok and result.message == "Нет доступа к папке вывода"
    assert list(out.glob(".tmp_*")) == []
    rec, _ = repo.get_generation(result.record_id)
    assert rec.status == "error"


def test_pdf_unavailable_is_recorded_as_error(env, monkeypatch):
    service, repo, _, _ = env
    monkeypatch.setattr(pdf_converter, "find_soffice", lambda: None)
    result = service.generate("contract_repair", VALUES, "pdf", now=NOW)
    assert not result.ok and "LibreOffice не найден" in result.message
    assert repo.get_generation(result.record_id)[0].status == "error"


def test_pdf_timeout_is_recorded_as_error(env, monkeypatch):
    service, repo, _, _ = env
    monkeypatch.setattr(pdf_converter, "find_soffice", lambda: "soffice")

    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="soffice", timeout=1)

    monkeypatch.setattr(pdf_converter.subprocess, "run", slow)
    result = service.generate("contract_repair", VALUES, "pdf", now=NOW)
    assert not result.ok and result.message == "Таймаут конвертации в PDF"


@pytest.mark.skipif(pdf_converter.find_soffice() is None, reason="LibreOffice не установлен")
def test_pdf_generated_with_real_libreoffice(env):
    service, _, _, _ = env
    result = service.generate("act_repair", VALUES, "pdf", now=NOW)
    assert result.ok and result.path.suffix == ".pdf"
    assert result.path.read_bytes()[:5] == b"%PDF-"


def test_document_number_with_slash_is_safe_in_file_name(env):
    service, _, _, _ = env
    result = service.generate("contract_repair", VALUES, "docx", now=NOW)
    assert "/" not in result.path.name and result.path.name.startswith("Д-2026_015_")


def test_same_number_does_not_overwrite_previous_file(env):
    service, _, _, _ = env
    first = service.generate("contract_repair", VALUES, "docx", now=NOW)
    second = service.generate("contract_repair", VALUES, "docx", now=NOW)
    assert first.path != second.path and first.path.exists() and second.path.exists()
