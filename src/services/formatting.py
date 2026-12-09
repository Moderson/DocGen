"""Подготовка значений для подстановки в шаблон: суммы и даты в русском формате."""
from decimal import Decimal


def to_decimal(value: str) -> Decimal:
    """'15000,50' или '15000.50' -> Decimal('15000.50')."""
    return Decimal(value.strip().replace(",", "."))


def format_amount(value: Decimal) -> str:
    """Decimal('15000.5') -> '15 000,50'."""
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def ddmmyyyy_to_iso(value: str) -> str:
    """'26.11.2026' -> '2026-11-26'."""
    d, m, y = value.strip().split(".")
    return f"{y}-{m}-{d}"


def build_context(values: dict[str, str]) -> dict[str, str]:
    """Контекст для docxtpl. Суммы и даты уже приведены к виду для печати."""
    return {
        "doc_number": values["doc_number"].strip(),
        "doc_date": values["doc_date"].strip(),
        "customer_name": values["customer_name"].strip(),
        "inn_customer": values["inn_customer"].strip(),
        "inn_contractor": values["inn_contractor"].strip(),
        "works": values["works"].strip(),
        "amount": format_amount(to_decimal(values["amount"])),
        "deadline": values["deadline"].strip(),
        "address": values.get("address", "").strip(),
    }
