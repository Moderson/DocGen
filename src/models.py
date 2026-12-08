"""Модели данных. Названия совпадают с WBS: Template, GenerationRecord, FieldValues."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Template:
    """Шаблон документа из реестра. Только чтение в приложении."""
    id: str
    name: str
    doc_type: str          # 'contract' | 'act'
    file_name: str
    sha256: str
    is_active: bool = True


@dataclass
class FieldValues:
    """Реквизиты одной генерации: ключ поля -> значение в виде текста."""
    values: dict[str, str] = field(default_factory=dict)


@dataclass
class GenerationRecord:
    """Запись истории генерации (таблица generation)."""
    template_id: str
    doc_number: str
    doc_date: str          # YYYY-MM-DD
    created_at: str        # ISO 8601
    operator: str
    output_format: str     # 'docx' | 'pdf'
    status: str            # 'ok' | 'error'
    output_path: str | None = None
    error_message: str | None = None
    id: int | None = None
