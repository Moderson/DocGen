"""Проверка демонстрационных сценариев без окна. Запасной вариант, если интерфейс не открывается при показе.

Запуск: python tools/demo_check.py
Работает во временной папке, рабочие данные не трогает.
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.infrastructure.repository import Repository  # noqa: E402
from src.services import template_registry  # noqa: E402
from src.services.generation_service import GenerationService  # noqa: E402
from src.ui.presenter import Presenter  # noqa: E402

VALID = {
    "doc_number": "Д-2026/020", "doc_date": "26.11.2026", "customer_name": "Демо Заказчик",
    "inn_customer": "500100732259", "inn_contractor": "500100732259", "works": "Демонстрация",
    "amount": "1000,00", "deadline": "10.12.2026", "address": "",
}


def scenario(name: str, check) -> bool:
    try:
        ok = check()
    except Exception as exc:  # показываем причину, а не падаем
        ok, detail = False, f"исключение: {exc}"
    else:
        detail = ""
    print(f"[{'OK' if ok else 'ОШИБКА'}] {name} {detail}")
    return ok


def main() -> int:
    tmp = Path(tempfile.mkdtemp())
    templates = tmp / "templates"
    shutil.copytree(config.TEMPLATES_DIR, templates)
    for f in templates.iterdir():
        f.chmod(0o644)
    repo = Repository(tmp / "demo.db")
    template_registry.seed(repo, templates)
    service = GenerationService(repo, templates, tmp / "out", operator="demo")
    p = Presenter(service, repo.list_active_templates(), repo.list_generations)
    results = []

    def s1():
        return len(p.template_list()) == 2
    results.append(scenario("1. Список шаблонов показан", s1))

    def s2():
        p.select_template("contract_repair")
        return p.open_form() and any("Договор" in line for line in p.card_lines())
    results.append(scenario("2. Карточка и переход к форме", s2))

    def s3():
        return p.can_submit(VALID) and not p.can_submit({**VALID, "inn_customer": ""})
    results.append(scenario("3. Кнопка активна только при корректной форме", s3))

    def s4():
        r = p.submit(VALID, "docx")
        return r.ok and r.path.exists()
    results.append(scenario("4. DOCX формируется и сохраняется", s4))

    def s5():
        r = p.submit({**VALID, "amount": "0,00"}, "docx")
        return not r.ok and "amount" in r.errors
    results.append(scenario("5. Ошибка суммы блокирует формирование", s5))

    def s6():
        rows = p.history_rows()
        return len(rows) == 1 and rows[0]["status"] == "Готово"
    results.append(scenario("6. Запись появилась в истории", s6))

    repo.close()
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nИтог: {sum(results)} из {len(results)} сценариев прошли")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
