"""Тесты логики интерфейса (день 9) без окна tkinter."""
import shutil

import pytest

from src import config
from src.infrastructure.repository import Repository
from src.services import template_registry
from src.services.generation_service import GenerationService
from src.ui.presenter import FORM_FIELDS, Presenter, Screen

VALID = {
    "doc_number": "Д-2026/015", "doc_date": "26.11.2026", "customer_name": "Иванов И.И.",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Ремонт ноутбука",
    "amount": "15000,50", "deadline": "05.12.2026", "address": "",
}


@pytest.fixture
def presenter(tmp_path):
    templates = tmp_path / "templates"
    shutil.copytree(config.TEMPLATES_DIR, templates)
    repo = Repository(tmp_path / "app.db")
    template_registry.seed(repo, templates)
    service = GenerationService(repo, templates, tmp_path / "out", operator="tester")
    yield Presenter(service, repo.list_active_templates())
    repo.close()


def test_list_shows_templates_sorted_by_name(presenter):
    names = [t.name for t in presenter.template_list()]
    assert names == sorted(names) and "Договор на ремонт" in names


def test_navigation_list_card_form_back(presenter):
    presenter.select_template("contract_repair")
    assert presenter.state.screen == Screen.CARD
    assert presenter.open_form() and presenter.state.screen == Screen.FORM
    presenter.back()
    assert presenter.state.screen == Screen.CARD
    presenter.back()
    assert presenter.state.screen == Screen.LIST and presenter.state.selected_template is None


def test_form_cannot_open_without_template(presenter):
    assert presenter.open_form() is False
    assert presenter.state.screen == Screen.LIST


def test_card_is_read_only_and_says_so(presenter):
    presenter.select_template("act_repair")
    lines = presenter.card_lines()
    assert any("Акт выполненных работ" in line for line in lines)
    assert any("Редактирование шаблона" in line for line in lines)


def test_submit_button_disabled_while_required_field_empty(presenter):
    presenter.select_template("contract_repair")
    assert presenter.can_submit({**VALID, "inn_customer": ""}) is False


def test_submit_button_enabled_for_valid_form(presenter):
    presenter.select_template("contract_repair")
    assert presenter.can_submit(VALID) is True


def test_field_errors_come_from_shared_validation(presenter):
    presenter.select_template("contract_repair")
    errors = presenter.check_form({**VALID, "amount": "0,00"})
    assert errors == {"amount": "Сумма должна быть больше 0,00"}


def test_submit_creates_file_through_business_logic(presenter):
    presenter.select_template("contract_repair")
    result = presenter.submit(VALID, "docx")
    assert result.ok and result.path.exists()


def test_submit_without_template_is_refused(presenter):
    result = presenter.submit(VALID, "docx")
    assert not result.ok and result.message == "Шаблон не выбран"


def test_form_has_all_required_fields_marked():
    required = [f.name for f in FORM_FIELDS if f.required]
    assert required == ["doc_number", "doc_date", "customer_name", "inn_customer",
                        "inn_contractor", "works", "amount", "deadline"]
