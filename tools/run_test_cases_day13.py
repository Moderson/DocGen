"""Прогон тест-кейсов дня 13 через интерфейсный слой (презентер) и ядро.

Окно tkinter не открывается: прогон проверяет то же, что видит пользователь в форме и истории.
Строки, помеченные [UI], выполняются вручную в окне на машине студента.
Запуск: python tools/run_test_cases_day13.py
"""
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.infrastructure.history_export import export_history_csv  # noqa: E402
from src.infrastructure.repository import Repository  # noqa: E402
from src.services import template_registry, validation_service as vs  # noqa: E402
from src.services.generation_service import GenerationService  # noqa: E402
from src.ui.presenter import Presenter  # noqa: E402

BASE = {
    "doc_number": "Д-2026/030", "doc_date": "26.11.2026", "customer_name": "Тестовый Заказчик",
    "inn_customer": "7707083893", "inn_contractor": "500100732259", "works": "Тестовые работы",
    "amount": "1000,00", "deadline": "10.12.2026", "address": "",
}
results = []


def case(tc, title, expected, actual_fn, ui=False):
    try:
        actual, ok = actual_fn()
    except Exception as exc:
        actual, ok = f"исключение: {exc}", False
    status = "Пройден" if ok else "Провален"
    method = "логика (презентер); в окне проверить вручную" if ui else "автоматически"
    results.append((tc, title, expected, actual, status, method))


def errors_for(**chg):
    return vs.validate({**BASE, **chg})


tmp = Path(tempfile.mkdtemp())
templates = tmp / "templates"
shutil.copytree(config.TEMPLATES_DIR, templates)
for f in templates.iterdir():
    f.chmod(0o644)
repo = Repository(tmp / "t.db")
template_registry.seed(repo, templates)
service = GenerationService(repo, templates, tmp / "out", operator="tester")
p = Presenter(service, repo.list_active_templates(), repo.list_generations)

case("TC-01", "Запуск приложения без окна (--check)", "Готово: шаблонов в реестре 2",
     lambda: (lambda r: (r.stdout.strip(), r.returncode == 0 and "шаблонов в реестре 2" in r.stdout))(
         subprocess.run([sys.executable, "-m", "src", "--check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")))

case("TC-02", "Генерация DOCX валидными данными", "Файл создан, запись в истории 'Готово'",
     lambda: (lambda r: (f"файл: {r.path.name if r.ok else r.message}", r.ok and r.path.exists()))(
         (p.select_template("contract_repair"), p.submit(BASE, "docx"))[1]))

case("TC-03", "Пустое обязательное поле блокирует кнопку", "Кнопка неактивна, ошибка под полем",
     lambda: (lambda ok: (f"логика: кнопка активна {ok}", not ok))(p.can_submit({**BASE, "customer_name": ""})), ui=True)

case("TC-04", "ИНН 10 цифр, контрольная сумма верна (граница)", "Ошибок нет",
     lambda: (str(errors_for(inn_customer="7707083893") or "ошибок нет"), not errors_for(inn_customer="7707083893")))

case("TC-05", "ИНН 10 цифр, контрольная сумма неверна", "Неверная контрольная сумма ИНН",
     lambda: (errors_for(inn_customer="7707083894").get("inn_customer"),
              errors_for(inn_customer="7707083894").get("inn_customer") == "Неверная контрольная сумма ИНН"))

case("TC-06", "ИНН 9 цифр (граница снизу)", "ИНН должен содержать 10 или 12 цифр",
     lambda: (errors_for(inn_customer="770708389").get("inn_customer"),
              errors_for(inn_customer="770708389").get("inn_customer") == "ИНН должен содержать 10 или 12 цифр"))

case("TC-07", "ИНН 11 цифр (между допустимыми длинами)", "ИНН должен содержать 10 или 12 цифр",
     lambda: (errors_for(inn_customer="77070838931").get("inn_customer"),
              errors_for(inn_customer="77070838931").get("inn_customer") == "ИНН должен содержать 10 или 12 цифр"))

case("TC-08", "Несуществующая дата 31.02.2026", "Срок выполнения: несуществующая дата",
     lambda: (errors_for(deadline="31.02.2026").get("deadline"),
              errors_for(deadline="31.02.2026").get("deadline") == "Срок выполнения: несуществующая дата"))

case("TC-09", "Срок выполнения равен дате документа (граница)", "Ошибок нет",
     lambda: ("ошибок нет" if not errors_for(deadline="26.11.2026") else errors_for(deadline="26.11.2026"),
              not errors_for(deadline="26.11.2026")))

case("TC-10", "Срок на день раньше даты документа", "Срок не может быть раньше даты документа",
     lambda: (errors_for(deadline="25.11.2026").get("deadline"),
              errors_for(deadline="25.11.2026").get("deadline") == "Срок не может быть раньше даты документа"))

case("TC-11", "Сумма 0,01 (граница снизу)", "Принимается",
     lambda: ("принимается" if not errors_for(amount="0,01") else errors_for(amount="0,01"),
              not errors_for(amount="0,01")))

case("TC-12", "Сумма 10 000 000,01 (граница сверху +0,01)", "Сумма не может превышать 10 000 000,00",
     lambda: (errors_for(amount="10000000,01").get("amount"),
              errors_for(amount="10000000,01").get("amount") == "Сумма не может превышать 10 000 000,00"))

case("TC-13", "Номер документа 21 символ (граница +1)", "Номер документа: до 20 символов...",
     lambda: (errors_for(doc_number="Д" * 21).get("doc_number"),
              "doc_number" in errors_for(doc_number="Д" * 21)))

def _tc14():
    blocker = tmp / "blocker"
    blocker.write_text("файл", encoding="utf-8")          # сначала создаём файл, потом передаём путь
    svc = GenerationService(repo, templates, blocker, operator="tester")
    r = svc.generate("contract_repair", BASE, "docx")
    return r.message, r.message.startswith("Папка вывода указана неверно")


case("TC-14", "Папка вывода указана файлом", "Папка вывода указана неверно", _tc14)

case("TC-15", "Экспорт истории в CSV", "CSV с заголовком и строками истории",
     lambda: (lambda path: (lambda n: (f"строк: {n}", n >= 1 and path.read_bytes().startswith(b'\xef\xbb\xbf')))(
         export_history_csv(repo.list_generations(), {"contract_repair": "Договор на ремонт"}, path)))(tmp / "h.csv"))

repo.close()
shutil.rmtree(tmp, ignore_errors=True)

print("| ID | Тест-кейс | Ожидаемый результат | Фактический результат | Статус | Способ |")
print("|---|---|---|---|---|---|")
for tc, title, expected, actual, status, method in results:
    print(f"| {tc} | {title} | {expected} | {actual} | {status} | {method} |")
print(f"\nИтог: пройдено {sum(1 for r in results if r[4]=='Пройден')} из {len(results)}")
