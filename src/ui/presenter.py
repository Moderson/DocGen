"""Логика интерфейса без tkinter: навигация, состояние формы, связь с ядром.

Правила проверки не дублируются: форма вызывает тот же validation_service,
что и генерация. Поэтому UI и ядро не могут разойтись в правилах.
"""
from dataclasses import dataclass, field
from enum import Enum

from src.models import Template
from src.services import validation_service
from src.services.generation_service import GenerationResult, GenerationService


class Screen(Enum):
    LIST = "list"      # список шаблонов
    CARD = "card"      # карточка выбранного шаблона (только чтение)
    FORM = "form"      # форма ввода реквизитов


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


class Presenter:
    def __init__(self, service: GenerationService, templates: list[Template]):
        self.service = service
        self._templates = {t.id: t for t in templates}
        self.state = UiState()

    # --- список и карточка (только чтение) ---

    def template_list(self) -> list[Template]:
        return sorted(self._templates.values(), key=lambda t: t.name)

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
        """Переход к форме возможен только при выбранном шаблоне."""
        if self.state.selected_template is None:
            return False
        self.state.screen = Screen.FORM
        return True

    def back(self) -> None:
        if self.state.screen == Screen.FORM:
            self.state.screen = Screen.CARD
        elif self.state.screen == Screen.CARD:
            self.state.selected_template = None
            self.state.screen = Screen.LIST

    # --- валидация на уровне формы ---

    def check_form(self, values: dict[str, str]) -> dict[str, str]:
        """Ошибки по полям. Вызывается при каждом изменении поля."""
        self.state.errors = validation_service.validate(values)
        return self.state.errors

    def can_submit(self, values: dict[str, str]) -> bool:
        """Кнопка «Сформировать» активна, только если форма заполнена и без ошибок."""
        if self.state.selected_template is None:
            return False
        return not self.check_form(values)

    # --- связь с бизнес-логикой ---

    def submit(self, values: dict[str, str], fmt: str) -> GenerationResult:
        template = self.state.selected_template
        if template is None:
            return GenerationResult(ok=False, message="Шаблон не выбран")
        result = self.service.generate(template.id, values, fmt)
        self.state.errors = result.errors
        return result
