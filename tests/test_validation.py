"""Unit-тесты предметной валидации (день 7)."""
from decimal import Decimal

from src.services import validation_service as vs

VALID = {
    "doc_number": "Д-2026/015", "doc_date": "26.11.2026", "customer_name": "Иванов И.И.",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Ремонт ноутбука",
    "amount": "15000,50", "deadline": "05.12.2026",
}


def test_valid_10_digits():
    assert vs.validate_inn("7707083893") is None


def test_valid_12_digits():
    assert vs.validate_inn("500100732259") is None


def test_invalid_checksum_10_digits():
    assert vs.validate_inn("7707083894") == "Неверная контрольная сумма ИНН"


def test_wrong_length():
    assert vs.validate_inn("12345") == "ИНН должен содержать 10 или 12 цифр"


def test_non_digits():
    assert vs.validate_inn("77070A38939") == "ИНН должен содержать только цифры"


def test_empty_inn_is_required():
    assert vs.validate_inn("   ") == "Поле ИНН обязательно для заполнения"


def test_nonexistent_date_rejected():
    assert vs.parse_date("31.02.2026", "Срок")[1] == "Срок: несуществующая дата"


def test_deadline_before_doc_date_rejected():
    values = {**VALID, "deadline": "01.11.2026"}
    assert vs.validate(values)["deadline"] == "Срок не может быть раньше даты документа"


def test_amount_boundaries():
    assert vs.parse_amount("0,00")[1] == "Сумма должна быть больше 0,00"
    assert vs.parse_amount("0,01")[0] == Decimal("0.01")
    assert vs.parse_amount("10000000,00")[0] == Decimal("10000000.00")
    assert vs.parse_amount("10000000,01")[1] == "Сумма не может превышать 10 000 000,00"
    assert vs.parse_amount("1 000,5 руб")[1] is not None


def test_valid_data_has_no_errors():
    assert vs.validate(VALID) == {}


def test_empty_required_field_blocks():
    values = {**VALID, "inn_customer": ""}
    assert "inn_customer" in vs.validate(values)
