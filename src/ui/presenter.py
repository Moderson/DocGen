"""Логика интерфейса без tkinter: экраны, состояния, валидация формы, история, предпросмотр.

Правила проверки не дублируются: форма вызывает тот же validation_service,
что и генерация. Поэтому интерфейс и ядро не расходятся в правилах.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum

from pathlib import Path

from src.infrastructure.history_export import export_history_csv
from src.models import GenerationRecord, Template
from src.services import validation_service
from src.services.formatting import build_context
from src.services.generation_service import GenerationResult, GenerationService


class Screen(Enum):
    LIST = "list"          # список шаблонов
    CARD = "card"          # карточка шаблона (только чтение)
    FORM = "form"          # форма ввода реквизитов
    HISTORY = "history"    # история генераций (только чтение)


@dataclass(frozen=True)
class FormField:
    name: str
    label: str
    required: bool


FORM_FIELDS = (
    FormField("doc_number", "Номер документа", True),
    FormField("doc_date", "Дата документа (ДД.ММ.ГГГГ)", True),
    FormField("customer_name", "Заказчик", True),
    FormField("inn_customer", "ИНН заказчика", True),
    FormField("inn_contractor", "ИНН исполнителя", True),
    FormField("works", "Перечень работ", True),
    FormField("amount", "Сумма, руб.", True),
    FormField("deadline", "Срок выполнения (ДД.ММ.ГГГГ)", True),
    FormField("address", "Адрес объекта", False),
)


@dataclass
class UiState:
    screen: Screen = Screen.LIST
    selected_template: Template | None = None
    errors: dict[str, str] = field(default_factory=dict)
    touched: set[str] = field(default_factory=set)   # поля, которые пользователь уже менял
    busy: bool = False                               # идёт формирование документа


class Presenter:
    def __init__(self, service: GenerationService, templates: list[Template],
                 history_provider: Callable[[], list[GenerationRecord]] = lambda: []):
        self.service = service
        self._templates = {t.id: t for t in templates}
        self._history = history_provider
        self.state = UiState()

    # --- список шаблонов и пустое состояние ---

    def template_list(self) -> list[Template]:
        return sorted(self._templates.values(), key=lambda t: t.name)

    def empty_templates_message(self) -> str | None:
        """D-04: если шаблонов нет, пользователь видит причину, а не пустой список."""
        if self._templates:
            return None
        return "Шаблоны не найдены. Обратитесь к администратору: нужны файлы в папке templates."

    # --- карточка (только чтение) ---

    def card_lines(self) -> list[str]:
        t = self.state.selected_template
        if t is None:
            return []
        kind = "Договор" if t.doc_type == "contract" else "Акт"
        return [f"Название: {t.name}", f"Вид: {kind}", f"Файл шаблона: {t.file_name}",
                "Редактирование шаблона в приложении не предусмотрено"]

    # --- навигация ---

    def select_template(self, template_id: str) -> None:
        self.state.selected_template = self._templates[template_id]
        self.state.screen = Screen.CARD

    def open_form(self) -> bool:
        if self.state.selected_template is None:
            return False
        self.state.screen = Screen.FORM
        self.state.touched.clear()
        self.state.errors = {}
        return True

    def open_history(self) -> None:
        self.state.screen = Screen.HISTORY

    def back(self) -> None:
        if self.state.screen in (Screen.FORM, Screen.HISTORY):
            self.state.screen = Screen.CARD if self.state.selected_template else Screen.LIST
        elif self.state.screen == Screen.CARD:
            self.state.selected_template = None
            self.state.screen = Screen.LIST

    # --- форма: валидация и предпросмотр ---

    def touch(self, name: str) -> None:
        self.state.touched.add(name)

    def check_form(self, values: dict[str, str]) -> dict[str, str]:
        """Все ошибки формы (для решения о кнопке)."""
        self.state.errors = validation_service.validate(values)
        return self.state.errors

    def visible_errors(self, values: dict[str, str]) -> dict[str, str]:
        """D-01: показываем ошибки только для полей, которые пользователь уже менял."""
        errors = self.check_form(values)
        return {k: v for k, v in errors.items() if k in self.state.touched}

    def can_submit(self, values: dict[str, str]) -> bool:
        if self.state.selected_template is None or self.state.busy:
            return False
        return not self.check_form(values)

    def preview_lines(self, values: dict[str, str]) -> list[str]:
        """Предпросмотр: строки документа с подставленными данными (без рендера DOCX)."""
        if self.state.selected_template is None or validation_service.validate(values):
            return []
        ctx = build_context(values)
        t = self.state.selected_template
        return [f"{t.name}", f"Номер: {ctx['doc_number']} от {ctx['doc_date']}",
                f"Заказчик: {ctx['customer_name']}, ИНН {ctx['inn_customer']}",
                f"Исполнитель: ИП Худайбердиев Анвар Муминжанович, ИНН {ctx['inn_contractor']}",
                f"Работы: {ctx['works']}", f"Сумма: {ctx['amount']} руб.",
                f"Срок: {ctx['deadline']}", f"Адрес: {ctx['address'] or '—'}"]

    # --- связь с бизнес-логикой ---

    def submit(self, values: dict[str, str], fmt: str) -> GenerationResult:
        template = self.state.selected_template
        if template is None:
            return GenerationResult(ok=False, message="Шаблон не выбран")
        self.state.busy = True          # D-03: окно знает, что идёт формирование
        try:
            result = self.service.generate(template.id, values, fmt)
        finally:
            self.state.busy = False
        self.state.errors = result.errors
        return result

    # --- история (только чтение) ---

    def history_view(self) -> tuple[list[dict[str, str]], str | None]:
        """Строки истории и текст пустого состояния. База читается один раз на показ экрана."""
        records = self._history()
        rows = [{
            "created_at": rec.created_at.replace("T", " "),
            "doc_number": rec.doc_number,
            "template": self._templates[rec.template_id].name if rec.template_id in self._templates else rec.template_id,
            "format": rec.output_format.upper(),
            "status": "Готово" if rec.status == "ok" else "Ошибка",
            "details": rec.output_path or rec.error_message or "",
        } for rec in records]
        empty = None if records else "История пуста: документы ещё не формировались."
        return rows, empty

    def history_rows(self) -> list[dict[str, str]]:
        return self.history_view()[0]

    def history_empty_message(self) -> str | None:
        return self.history_view()[1]

    def export_history(self, path) -> int:
        """Экспорт истории в CSV для бухгалтерии. Возвращает число строк."""
        names = {t.id: t.name for t in self._templates.values()}
        return export_history_csv(self._history(), names, Path(path))
