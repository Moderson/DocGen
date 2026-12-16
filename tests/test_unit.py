"""Unit-тесты ключевых функций (день 14). Внешних сервисов нет: репозиторий и рендер подменены."""
from decimal import Decimal
from pathlib import Path

import pytest

from src.models import GenerationRecord, Template
from src.services import validation_service as vs
from src.services.formatting import build_context, ddmmyyyy_to_iso, format_amount, to_decimal
from src.services.generation_service import GenerationService, _safe_stem

BASE = {
    "doc_number": "Д-2026/040", "doc_date": "26.11.2026", "customer_name": "Юнит Заказчик",
    "inn_customer": "7707083893", "inn_contractor": "500100732259", "works": "Работы",
    "amount": "1000,00", "deadline": "10.12.2026", "address": "",
}


# 1. Проверка ИНН
@pytest.mark.parametrize("inn, expected", [
    ("7707083893", None),                       # 10 цифр, верная сумма
    ("500100732259", None),                     # 12 цифр, верная сумма
    ("7707083894", "Неверная контрольная сумма ИНН"),
    ("", "Поле ИНН обязательно для заполнения"),
    ("77070A3893", "ИНН должен содержать только цифры"),
])
def test_validate_inn(inn, expected):
    assert vs.validate_inn(inn) == expected


# 2. Разбор дат
@pytest.mark.parametrize("value, ok", [("26.11.2026", True), ("29.02.2024", True),
                                       ("29.02.2026", False), ("2026-11-26", False), ("", False)])
def test_parse_date(value, ok):
    parsed, error = vs.parse_date(value, "Дата")
    assert (parsed is not None) == ok and (error is None) == ok


# 3. Разбор сумм
@pytest.mark.parametrize("value, ok", [("0,01", True), ("10000000,00", True),
                                       ("0,00", False), ("10000000,01", False), ("12,345", False), ("-5", False)])
def test_parse_amount(value, ok):
    amount, error = vs.parse_amount(value)
    assert (amount is not None) == ok and (error is None) == ok


# 4. Форматирование сумм и дат для документа
def test_format_amount_for_document():
    assert format_amount(Decimal("15000.5")) == "15 000,50"


def test_to_decimal_accepts_comma_and_dot():
    assert to_decimal("15000,50") == to_decimal("15000.50") == Decimal("15000.50")


def test_ddmmyyyy_to_iso():
    assert ddmmyyyy_to_iso("26.11.2026") == "2026-11-26"


def test_build_context_fills_default_address():
    ctx = build_context(BASE)
    assert ctx["amount"] == "1 000,00" and ctx["address"] == ""


# 5. Очистка имени файла
@pytest.mark.parametrize("number, expected", [
    ("Д-2026/015", "Д-2026_015_2026-11-26"),
    ("А\\Б", "А_Б_2026-11-26"),
])
def test_safe_stem(number, expected):
    assert _safe_stem(number, "2026-11-26") == expected


# 6-7. Генерация с подменёнными зависимостями
class FakeRepo:
    """Имитация репозитория: запоминает вызовы, не использует базу."""
    def __init__(self, template):
        self.template = template
        self.created = []

    def get_template(self, template_id):
        return self.template if template_id == self.template.id else None

    def create_generation(self, rec, values):
        self.created.append((rec, values))
        return len(self.created)


@pytest.fixture
def fake_service(tmp_path, monkeypatch):
    template = Template(id="contract_repair", name="Договор", doc_type="contract",
                        file_name="contract_repair.docx", sha256="x")
    templates_dir = tmp_path / "templates"
    templates_dir.mkdir()
    (templates_dir / "contract_repair.docx").write_bytes(b"template")
    monkeypatch.setattr("src.services.generation_service.template_registry.sha256_of",
                        lambda path: "x")
    rendered = []

    def fake_render(template_path, context, out_path):
        rendered.append(context)
        out_path.write_bytes(b"docx")

    monkeypatch.setattr("src.services.generation_service.render_docx", fake_render)
    repo = FakeRepo(template)
    service = GenerationService(repo, templates_dir, tmp_path / "out", operator="unit")
    return service, repo, rendered


def test_invalid_data_does_not_render_or_write_history(fake_service):
    service, repo, rendered = fake_service
    result = service.generate("contract_repair", {**BASE, "works": ""}, "docx")
    assert not result.ok and "works" in result.errors
    assert rendered == [] and repo.created == []


def test_valid_data_renders_and_writes_one_history_record(fake_service):
    service, repo, rendered = fake_service
    result = service.generate("contract_repair", BASE, "docx")
    assert result.ok and result.path.exists()
    assert len(rendered) == 1 and rendered[0]["amount"] == "1 000,00"
    assert len(repo.created) == 1
    rec, values = repo.created[0]
    assert rec.status == "ok" and rec.doc_date == "2026-11-26" and values["amount"] == "1000.00"
