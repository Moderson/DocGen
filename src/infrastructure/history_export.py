"""Экспорт истории в CSV для бухгалтерии. Разделитель «;», кодировка UTF-8 с BOM — открывается в Excel."""
import csv
from pathlib import Path

from src.models import GenerationRecord

HEADERS = ["Дата и время", "Номер документа", "Дата документа", "Шаблон", "Формат", "Статус", "Файл или ошибка"]


def export_history_csv(records: list[GenerationRecord], template_names: dict[str, str], path: Path) -> int:
    """Пишет строки истории в CSV. Возвращает количество строк данных."""
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(HEADERS)
        for rec in records:
            writer.writerow([
                rec.created_at.replace("T", " "),
                rec.doc_number,
                rec.doc_date,
                template_names.get(rec.template_id, rec.template_id),
                rec.output_format.upper(),
                "Готово" if rec.status == "ok" else "Ошибка",
                rec.output_path or rec.error_message or "",
            ])
    return len(records)
