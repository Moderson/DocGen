"""Создаёт вымышленные шаблоны DOCX в templates/. Запускается один раз при подготовке проекта."""
from pathlib import Path
from docx import Document

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


def _doc(title: str, lines: list[str]) -> Document:
    d = Document()
    d.add_heading(title, level=1)
    for line in lines:
        d.add_paragraph(line)
    return d


def main() -> None:
    TEMPLATES.mkdir(exist_ok=True)
    contract = _doc("ДОГОВОР № {{ doc_number }} от {{ doc_date }}", [
        "Заказчик: {{ customer_name }}, ИНН {{ inn_customer }}.",
        "Исполнитель: ИП Худайбердиев Анвар Муминжанович, ИНН {{ inn_contractor }}.",
        "Перечень работ: {{ works }}.",
        "Сумма: {{ amount }} руб.",
        "Срок выполнения: {{ deadline }}.",
        "Адрес объекта: {{ address or '—' }}.",
    ])
    contract.save(TEMPLATES / "contract_repair.docx")
    act = _doc("АКТ ВЫПОЛНЕННЫХ РАБОТ № {{ doc_number }} от {{ doc_date }}", [
        "Заказчик: {{ customer_name }}, ИНН {{ inn_customer }}.",
        "Исполнитель: ИП Худайбердиев Анвар Муминжанович, ИНН {{ inn_contractor }}.",
        "Выполненные работы: {{ works }}.",
        "Сумма: {{ amount }} руб.",
        "Срок выполнения: {{ deadline }}.",
        "Адрес объекта: {{ address or '—' }}.",
    ])
    act.save(TEMPLATES / "act_repair.docx")
    print("created:", sorted(p.name for p in TEMPLATES.glob("*.docx")))


if __name__ == "__main__":
    main()
