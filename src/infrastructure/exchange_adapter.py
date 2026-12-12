"""Файловый обмен: после успешной генерации пишет JSON в папку обмена.

Это мок-адаптер вместо интеграции с 1С: реальный формат и получатель не согласованы.
Формат описан в docs/schemas/generation_v1.json и подлежит согласованию с принимающей стороной.
"""
import json
from pathlib import Path

from src.models import GenerationRecord

SCHEMA_VERSION = "1.0"


class ExchangeAdapter:
    def __init__(self, folder: Path):
        self.folder = folder

    def write_generation(self, rec: GenerationRecord, values: dict[str, str]) -> Path:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "generation_id": rec.id,
            "template_id": rec.template_id,
            "doc_number": rec.doc_number,
            "doc_date": rec.doc_date,
            "created_at": rec.created_at,
            "operator": rec.operator,
            "output_format": rec.output_format,
            "output_path": rec.output_path,
            "requisites": values,
        }
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / f"generation_{rec.id}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
