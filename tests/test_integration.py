"""Интеграционные проверки (день 11): экспорт, файловый обмен, папка вывода из config, защита шаблонов."""
import csv
import json
import shutil
import stat
from datetime import datetime

import pytest

from src import config
from src.infrastructure.exchange_adapter import SCHEMA_VERSION, ExchangeAdapter
from src.infrastructure.history_export import HEADERS, export_history_csv
from src.infrastructure.repository import Repository
from src.services import template_registry
from src.services.generation_service import GenerationService


def _writable_copy(src, dst):
    """Копия шаблонов с правом записи: исходная папка может быть защищена на чтение (день 11)."""
    shutil.copytree(src, dst)
    for f in dst.iterdir():
        f.chmod(0o644)

VALUES = {
    "doc_number": "Д-2026/017", "doc_date": "26.11.2026", "customer_name": "Сидоров С.С.",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Чистка ноутбука",
    "amount": "2500,00", "deadline": "12.12.2026", "address": "",
}
NOW = datetime(2026, 11, 26, 9, 0, 0)


@pytest.fixture
def env(tmp_path):
    templates = tmp_path / "templates"
    _writable_copy(config.TEMPLATES_DIR, templates)
    repo = Repository(tmp_path / "app.db")
    template_registry.seed(repo, templates)
    exchange = ExchangeAdapter(tmp_path / "exchange")
    service = GenerationService(repo, templates, tmp_path / "out", operator="tester", exchange=exchange)
    yield service, repo, tmp_path
    repo.close()


def test_history_csv_is_excel_friendly(env, tmp_path):
    service, repo, _ = env
    service.generate("contract_repair", VALUES, "docx", now=NOW)
    recs = repo.list_generations()
    target = tmp_path / "history.csv"
    count = export_history_csv(recs, {"contract_repair": "Договор на ремонт"}, target)
    assert count == 1
    raw = target.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")                 # BOM для Excel
    rows = list(csv.reader(target.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))
    assert rows[0] == HEADERS
    assert rows[1][1] == "Д-2026/017" and rows[1][3] == "Договор на ремонт" and rows[1][5] == "Готово"


def test_exchange_file_written_and_matches_schema_fields(env):
    service, repo, tmp = env
    result = service.generate("contract_repair", VALUES, "docx", now=NOW)
    files = list((tmp / "exchange").glob("generation_*.json"))
    assert len(files) == 1
    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert data["schema_version"] == SCHEMA_VERSION == "1.0"
    assert data["generation_id"] == result.record_id
    assert data["output_format"] == "docx"
    assert data["requisites"]["amount"] == "2500.00"
    # Обязательные поля формата обмена (см. docs/schemas/generation_v1.json).
    # Список задан здесь, поэтому тест работает без файла схемы.
    required = ["schema_version", "generation_id", "template_id", "doc_number", "doc_date",
                "created_at", "operator", "output_format", "output_path", "requisites"]
    assert all(key in data for key in required)


def test_no_exchange_file_for_failed_generation(env):
    service, _, tmp = env
    service.generate("contract_repair", {**VALUES, "inn_customer": ""}, "docx", now=NOW)
    assert not (tmp / "exchange").exists() or not any((tmp / "exchange").iterdir())


def test_exchange_failure_does_not_cancel_document(env, monkeypatch):
    service, repo, tmp = env

    def broken(*args, **kwargs):
        raise OSError("папка обмена недоступна")

    monkeypatch.setattr(service.exchange, "write_generation", broken)
    result = service.generate("contract_repair", VALUES, "docx", now=NOW)
    assert result.ok and result.path.exists()
    assert repo.get_generation(result.record_id)[0].status == "ok"


def test_output_folder_from_config_ini(tmp_path, monkeypatch):
    target = tmp_path / "мои_документы"
    (tmp_path / "config.ini").write_text(f"[paths]\noutput_dir = {target}\n", encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    assert config.load_output_dir() == target


def test_templates_become_read_only_on_disk(env):
    _, _, tmp = env
    template_registry.protect_templates(tmp / "templates")
    mode = (tmp / "templates" / "contract_repair.docx").stat().st_mode
    assert mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0
