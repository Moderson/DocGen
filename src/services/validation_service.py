"""Предметные проверки реквизитов. Не зависит от UI и базы данных."""
import re
from datetime import date, datetime
from decimal import Decimal

REQUIRED_FIELDS = (
    "doc_number", "doc_date", "customer_name", "inn_customer",
    "inn_contractor", "works", "amount", "deadline",
)
FIELD_TITLES = {
    "doc_number": "Номер документа",
    "doc_date": "Дата документа",
    "customer_name": "Заказчик",
    "inn_customer": "ИНН заказчика",
    "inn_contractor": "ИНН исполнителя",
    "works": "Перечень работ",
    "amount": "Сумма",
    "deadline": "Срок выполнения",
    "address": "Адрес объекта",
}
MAX_AMOUNT = Decimal("10000000.00")

_W10 = (2, 4, 10, 3, 5, 9, 4, 6, 8)
_W12_11 = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_W12_12 = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_DOC_NUMBER = re.compile(r"^[0-9A-Za-zА-Яа-яЁё/\-]{1,20}$")
_DATE_FORMAT = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_AMOUNT_FORMAT = re.compile(r"^\d+([.,]\d{1,2})?$")


def _checksum(digits: list[int], weights: tuple[int, ...]) -> int:
    return sum(d * w for d, w in zip(digits, weights)) % 11 % 10


def validate_inn(value: str) -> str | None:
    """Возвращает текст ошибки или None, если ИНН корректен."""
    v = value.strip()
    if not v:
        return "Поле ИНН обязательно для заполнения"
    if not (v.isascii() and v.isdigit()):
        return "ИНН должен содержать только цифры"
    if len(v) not in (10, 12):
        return "ИНН должен содержать 10 или 12 цифр"
    d = [int(c) for c in v]
    if len(v) == 10:
        ok = _checksum(d, _W10) == d[9]
    else:
        ok = _checksum(d, _W12_11) == d[10] and _checksum(d, _W12_12) == d[11]
    return None if ok else "Неверная контрольная сумма ИНН"


def parse_date(value: str, title: str) -> tuple[date | None, str | None]:
    """Разбирает дату ДД.ММ.ГГГГ. Возвращает (дата, ошибка)."""
    v = value.strip()
    if not _DATE_FORMAT.match(v):
        return None, f"{title}: дата должна быть в формате ДД.ММ.ГГГГ"
    try:
        return datetime.strptime(v, "%d.%m.%Y").date(), None
    except ValueError:
        return None, f"{title}: несуществующая дата"


def parse_amount(value: str) -> tuple[Decimal | None, str | None]:
    """Разбирает сумму. Только число с точкой или запятой, до 2 знаков."""
    v = value.strip()
    if not _AMOUNT_FORMAT.match(v):
        return None, "Сумма: только число, до 2 знаков после запятой"
    amount = Decimal(v.replace(",", "."))
    if amount <= 0:
        return None, "Сумма должна быть больше 0,00"
    if amount > MAX_AMOUNT:
        return None, "Сумма не может превышать 10 000 000,00"
    return amount, None


def validate(values: dict[str, str]) -> dict[str, str]:
    """Возвращает словарь {поле: текст ошибки}. Пустой словарь — данные корректны."""
    errors = _check_required(values)
    _check_doc_number(values, errors)
    _check_inns(values, errors)
    _check_dates(values, errors)
    _check_amount(values, errors)
    return errors


def _check_required(values: dict[str, str]) -> dict[str, str]:
    return {name: f"Поле «{FIELD_TITLES[name]}» обязательно для заполнения"
            for name in REQUIRED_FIELDS if not values.get(name, "").strip()}


def _check_doc_number(values: dict[str, str], errors: dict[str, str]) -> None:
    if "doc_number" not in errors and not _DOC_NUMBER.match(values["doc_number"].strip()):
        errors["doc_number"] = "Номер документа: до 20 символов, буквы, цифры, «-» и «/»"


def _check_inns(values: dict[str, str], errors: dict[str, str]) -> None:
    for name in ("inn_customer", "inn_contractor"):
        if name not in errors:
            message = validate_inn(values[name])
            if message:
                errors[name] = message


def _check_dates(values: dict[str, str], errors: dict[str, str]) -> None:
    doc_date = deadline = None
    if "doc_date" not in errors:
        doc_date, message = parse_date(values["doc_date"], "Дата документа")
        if message:
            errors["doc_date"] = message
    if "deadline" not in errors:
        deadline, message = parse_date(values["deadline"], "Срок выполнения")
        if message:
            errors["deadline"] = message
    if doc_date and deadline and deadline < doc_date:
        errors["deadline"] = "Срок не может быть раньше даты документа"


def _check_amount(values: dict[str, str], errors: dict[str, str]) -> None:
    if "amount" not in errors:
        _, message = parse_amount(values["amount"])
        if message:
            errors["amount"] = message
