"""Подстановка данных в шаблон DOCX (docxtpl)."""
from pathlib import Path

from docxtpl import DocxTemplate


def render_docx(template_path: Path, context: dict[str, str], out_path: Path) -> None:
    doc = DocxTemplate(str(template_path))
    doc.render(context)
    doc.save(str(out_path))
