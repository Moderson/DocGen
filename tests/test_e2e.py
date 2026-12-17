"""Сквозные сценарии (день 10): от выбора шаблона до записи в истории, через презентер."""
import shutil

import pytest

from src import config
from src.infrastructure.repository import Repository
from src.services import template_registry
from src.services.generation_service import GenerationService
from src.ui.presenter import Presenter


def _writable_copy(src, dst):
    """Копия шаблонов с правом записи: исходная папка может быть защищена на чтение (день 11)."""
    shutil.copytree(src, dst)
    for f in dst.iterdir():
        f.chmod(0o644)

VALID = {
    "doc_number": "Д-2026/016", "doc_date": "26.11.2026", "customer_name": "Петров П.П.",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Замена матрицы",
    "amount": "4500", "deadline": "10.12.2026", "address": "ул. Сенная, 104",
}


@pytest.fixture
def app(tmp_path):
    templates = tmp_path / "templates"
    _writable_copy(config.TEMPLATES_DIR, templates)
    repo = Repository(tmp_path / "app.db")
    template_registry.seed(repo, templates)
    service = GenerationService(repo, templates, tmp_path / "out", operator="tester")
    presenter = Presenter(service, repo.list_active_templates(), repo.list_generations)
    yield presenter, repo
    repo.close()


def test_scenario_success_docx_to_history(app):
    p, repo = app
    p.select_template("act_repair")
    assert p.open_form()
    assert p.can_submit(VALID)
    result = p.submit(VALID, "docx")
    assert result.ok and result.path.exists()
    rows = p.history_rows()
    assert len(rows) == 1
    assert rows[0]["status"] == "Готово" and rows[0]["template"] == "Акт выполненных работ"
    assert rows[0]["doc_number"] == "Д-2026/016"


def test_scenario_invalid_input_blocks_and_writes_nothing(app):
    p, repo = app
    p.select_template("contract_repair")
    p.open_form()
    bad = {**VALID, "inn_contractor": "123"}
    assert p.can_submit(bad) is False
    assert repo.list_generations() == []


def test_scenario_failed_generation_is_visible_in_history(app, monkeypatch):
    p, repo = app
    p.select_template("contract_repair")
    p.open_form()
    (p.service.output_dir.parent / "out").mkdir(exist_ok=True)
    blocker = p.service.output_dir.parent / "blocker"
    blocker.write_text("файл", encoding="utf-8")
    p.service.output_dir = blocker            # D-02: папка вывода указана файлом
    result = p.submit(VALID, "docx")
    assert not result.ok and result.message.startswith("Папка вывода указана неверно")
    row = p.history_rows()[0]
    assert row["status"] == "Ошибка" and row["details"].startswith("Папка вывода")


def test_scenario_back_and_forth_keeps_history(app):
    p, repo = app
    p.select_template("contract_repair")
    p.open_form()
    p.submit(VALID, "docx")
    p.back()
    p.back()
    p.open_history()
    assert len(p.history_rows()) == 1
