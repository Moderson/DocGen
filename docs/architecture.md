# Архитектура модуля (день 4)

## 1. Слои

Модуль строится в три слоя с одним правилом зависимостей: верхний слой вызывает нижний, но не наоборот.

| Слой | Что входит | Что не делает |
|---|---|---|
| UI (tkinter) | окно, форма реквизитов, список шаблонов, предпросмотр, экран истории | не работает с файлами и базой напрямую |
| Сервисы | генерация документа, валидация, реестр шаблонов, история | не знает про tkinter |
| Инфраструктура | рендер DOCX (docxtpl), конвертация в PDF (LibreOffice), SQLite, конфигурация | не вызывает UI и не принимает решений о бизнес-правилах |

Так валидацию и генерацию можно проверить тестами без запуска окна.

## 2. Структура папок (src/)

```
src/
  __main__.py          точка входа
  config.py            пути: папка вывода, файл БД, каталог шаблонов
  ui/
    main_window.py
    requisites_form.py
    template_list.py
    preview_panel.py
    history_view.py
  services/
    generation_service.py
    validation_service.py
    template_registry.py
    history_service.py
  infrastructure/
    renderer.py        docxtpl
    pdf_converter.py   LibreOffice headless
    repository.py      sqlite3
  models.py            Requisites, Template, GenerationRecord
templates/             шаблоны DOCX, только чтение
tests/
```

## 3. Классы и функции

```mermaid
classDiagram
    class MainWindow {
        +show_form()
        +show_history()
    }
    class RequisitesForm {
        +collect() Requisites
        +show_errors(dict)
    }
    class GenerationService {
        +generate(template_id, requisites, fmt) GenerationResult
    }
    class ValidationService {
        +validate(requisites) dict
        +validate_inn(value) bool
        +validate_date(value) bool
        +validate_amount(value) bool
    }
    class TemplateRegistry {
        +list_active() list
        +get(template_id) Template
    }
    class Renderer {
        +render_docx(template_path, context, out_path)
    }
    class PdfConverter {
        +to_pdf(docx_path, pdf_path)
    }
    class Repository {
        +save_generation(record, requisites)
        +list_generations(filters) list
    }
    MainWindow --> RequisitesForm
    MainWindow --> GenerationService
    GenerationService --> ValidationService
    GenerationService --> TemplateRegistry
    GenerationService --> Renderer
    GenerationService --> PdfConverter
    GenerationService --> Repository
```

## 4. Решения и обоснования

- **Валидация отдельно от генерации.** Ни один файл не создаётся, пока ValidationService не вернул пустой список ошибок. Это выполняет требование «пустые обязательные поля блокируются».
- **Шаблоны — только чтение.** TemplateRegistry читает шаблоны из каталога templates/ и проверяет их хеш SHA-256. Приложение не предоставляет функции изменения шаблонов.
- **Временный файл.** Renderer пишет во временный файл, затем он переносится в папку вывода. Недописанных документов не остаётся.
- **Стек.** Python 3.11, tkinter, docxtpl (построен на python-docx, поэтому пункт WBS «python-docx» закрыт этим выбором), LibreOffice для PDF, SQLite. Подтверждено наставником.
