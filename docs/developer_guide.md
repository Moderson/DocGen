# Руководство разработчика

## 1. Структура проекта

```
README.md                 описание, запуск, структура
requirements.txt          зависимости: docxtpl, pytest
config.ini.example        шаблон настроек (config.ini не попадает в Git)
run_tests.bat             запуск всех тестов одной командой (Windows)
.github/workflows/        автоматический запуск тестов (GitHub Actions)
src/
  __main__.py             точка входа: python -m src [--check]
  config.py               пути: шаблоны, база, папка вывода
  models.py               Template, FieldValues, GenerationRecord
  services/               логика
    validation_service.py проверки реквизитов (ИНН, даты, суммы)
    generation_service.py генерация: проверка шаблона, файл, история, обмен
    template_registry.py  реестр шаблонов, SHA-256, защита на чтение
    formatting.py         суммы и даты для документа
  infrastructure/         внешние системы
    repository.py         SQLite: шаблоны и история
    renderer.py           подстановка в DOCX (docxtpl)
    pdf_converter.py      PDF через LibreOffice
    history_export.py     CSV для бухгалтерии
    exchange_adapter.py   файловый обмен (мок вместо 1С)
    logging_setup.py      лог в data/app.log
  ui/
    presenter.py          логика экранов без tkinter (тестируется)
    main_window.py        окно tkinter (тонкий слой)
templates/                шаблоны DOCX (только чтение)
tools/                    служебные скрипты: создание шаблонов, демонстрация, замеры
tests/                    тесты (82)
docs/                     документация по дням и этапам
```

Слои: интерфейс → логика → инфраструктура. Интерфейс не работает с файлами и базой напрямую. Логика проверки одна для формы и для генерации.

## 2. Окружение
- Python 3.11 (проверено на 3.11 и 3.12).
- Зависимости: `pip install -r requirements.txt`.
- LibreOffice — только для PDF. Тесты PDF пропускаются без него.

## 3. Тесты
- Все тесты: `python -m pytest` или `run_tests.bat`.
- Только unit-тесты (быстрые, без внешних сервисов): `python -m pytest tests/test_unit.py tests/test_validation.py`.
- Проверка без окна: `python -m src --check`.
- Демонстрация без окна: `python tools/demo_check.py`.
- Тест-кейсы дня 13: `python tools/run_test_cases_day13.py`.
- Замер производительности: `python tools/bench_day15.py`.
- Автоматический запуск: GitHub Actions на Windows при каждом push (`.github/workflows/tests.yml`).

## 4. Как добавить шаблон
1. Создайте файл DOCX с метками вида `{{ doc_number }}` (поля — в `build_context` в services/formatting.py).
2. Положите файл в `templates/`.
3. Добавьте запись в `REGISTRY` в `services/template_registry.py`: id, название, вид, имя файла.
4. Запустите приложение: шаблон зарегистрируется, контрольная сумма запишется в базу.
5. Для существующих шаблонов сверяется SHA-256. Если файл меняется, снимите защиту на чтение (`attrib -R` в Windows) и перерегистрируйте шаблон.

## 5. Как добавить поле в форму
1. Добавьте поле в `FORM_FIELDS` в `ui/presenter.py` и в `FIELD_TITLES` в `services/validation_service.py`.
2. Если поле обязательно, добавьте его в `REQUIRED_FIELDS`.
3. Добавьте правило проверки в соответствующую функцию `_check_*` в `validation_service.py`.
4. Добавьте значение в контекст шаблона в `build_context` (`services/formatting.py`).
5. Добавьте метку в шаблон DOCX.
6. Добавьте тесты на граничные значения в `tests/test_validation.py` и `tests/test_unit.py`.

## 6. Логи и диагностика
Лог: `data/app.log`. Ошибки, которые понятны пользователю, в лог пишутся без стека. Непредвиденные ошибки — со стеком.

## 7. Сборка в exe (не проверено)
Задача сборки в один файл для Windows не выполнялась и не проверялась. Ориентир: PyInstaller (`pip install pyinstaller`, затем `pyinstaller -m src`). Перед использованием проверьте, что шаблоны и папка templates попадают в сборку. Если сборка понадобится для показа, сделайте её отдельно и проверьте запуск на чистой машине.

## 8. Частые проблемы
- «Выполнение сценариев запрещено» в PowerShell: используйте `.\.venv\Scripts\python.exe` вместо activate.
- `No module named docxtpl` или `pytest`: окно запущено глобальным Python. Используйте команды через `.venv`.
- Тесты PDF пропущены: LibreOffice не установлен.

## 9. Стандарт оформления
Стандарт предприятия по оформлению документации не получен, документы оформлены в формате Markdown. Если предприятие требует ГОСТ или внутренний шаблон, документы переносятся в него на этапе защиты.
