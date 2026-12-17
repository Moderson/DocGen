"""Тесты логики интерфейса (день 9) без окна tkinter."""
import shutil

import pytest

from src import config
from src.infrastructure.repository import Repository
from src.services import template_registry
from src.services.generation_service import GenerationService
from src.ui.presenter import FORM_FIELDS, Presenter, Screen


def _writable_copy(src, dst):
    """Копия шаблонов с правом записи: исходная папка может быть защищена на чтение (день 11)."""
    shutil.copytree(src, dst)
    for f in dst.iterdir():
        f.chmod(0o644)

VALID = {
    "doc_number": "Д-2026/015", "doc_date": "26.11.2026", "customer_name": "Иванов И.И.",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Ремонт ноутбука",
    "amount": "15000,50", "deadline": "05.12.2026", "address": "",
}


@pytest.fixture
def presenter(tmp_path):
    templates = tmp_path / "templates"
    _writable_copy(config.TEMPLATES_DIR, templates)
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


def test_errors_hidden_until_field_touched(presenter):
    """D-01: на пустой форме ошибки не показываются, пока пользователь не менял поле."""
    presenter.select_template("contract_repair")
    presenter.open_form()
    empty = {f.name: "" for f in FORM_FIELDS}
    assert presenter.visible_errors(empty) == {}
    presenter.touch("inn_customer")
    assert list(presenter.visible_errors(empty)) == ["inn_customer"]


def test_busy_state_disables_submit(presenter, monkeypatch):
    """D-03: во время формирования кнопка неактивна."""
    presenter.select_template("contract_repair")
    seen = {}

    def spy(template_id, values, fmt):
        seen["busy"] = presenter.state.busy
        from src.services.generation_service import GenerationResult
        return GenerationResult(ok=True)

    monkeypatch.setattr(presenter.service, "generate", spy)
    presenter.submit(VALID, "docx")
    assert seen["busy"] is True and presenter.state.busy is False


def test_empty_templates_message_shown(tmp_path):
    """D-04: без шаблонов пользователь видит причину."""
    from src.services.generation_service import GenerationService
    repo = Repository(tmp_path / "e.db")
    p = Presenter(GenerationService(repo, tmp_path, tmp_path / "o", "t"), [])
    assert "Шаблоны не найдены" in p.empty_templates_message()
    repo.close()


def test_history_empty_state_message(presenter):
    assert presenter.history_empty_message() is not None
    assert presenter.history_rows() == []


def test_preview_shows_entered_data(presenter):
    presenter.select_template("contract_repair")
    lines = presenter.preview_lines(VALID)
    assert any("Сумма: 15 000,50 руб." in line for line in lines)
    assert presenter.preview_lines({**VALID, "amount": "0,00"}) == []


def test_back_from_history_returns_to_card(presenter):
    presenter.select_template("contract_repair")
    presenter.open_history()
    presenter.back()
    assert presenter.state.screen == Screen.CARD


def test_export_history_through_presenter(presenter, tmp_path):
    """Экспорт через презентер (после рефакторинга метод снова проверяется тестом)."""
    presenter.select_template("contract_repair")
    presenter.submit(VALID, "docx")
    target = tmp_path / "h.csv"
    count = presenter.export_history(target)
    assert count == 0 and target.exists()   # презентер фикстуры без провайдера истории
