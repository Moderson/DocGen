# Сценарии: диаграммы последовательности (день 4)

## Сценарий 1. Успешная генерация DOCX

```mermaid
sequenceDiagram
    actor M as Менеджер
    participant UI as RequisitesForm
    participant GS as GenerationService
    participant VS as ValidationService
    participant TR as TemplateRegistry
    participant R as Renderer
    participant REP as Repository
    M->>UI: заполняет реквизиты, выбирает шаблон и «Сформировать»
    UI->>GS: generate(template_id, requisites, "docx")
    GS->>VS: validate(requisites)
    VS-->>GS: пустой список ошибок
    GS->>TR: get(template_id)
    TR-->>GS: Template (sha256 совпадает)
    GS->>R: render_docx(template, context, temp_path)
    R-->>GS: готово
    GS->>GS: перенос во временный файл в папку вывода
    GS->>REP: save_generation(record ok, requisites)
    REP-->>GS: id записи
    GS-->>UI: GenerationResult(path, id)
    UI-->>M: путь к файлу, запись в истории
```

## Сценарий 2. Блокировка при ошибке валидации

```mermaid
sequenceDiagram
    actor M as Менеджер
    participant UI as RequisitesForm
    participant GS as GenerationService
    participant VS as ValidationService
    M->>UI: «Сформировать» при пустом ИНН заказчика
    UI->>GS: generate(template_id, requisites, "docx")
    GS->>VS: validate(requisites)
    VS-->>GS: {inn_customer: "Поле ИНН обязательно"}
    GS-->>UI: GenerationResult(error, fields)
    UI-->>M: сообщение у поля ИНН, файл не создан, запись в истории не добавлена
```

## Сценарий 3. Ошибка записи в папку вывода

```mermaid
sequenceDiagram
    actor M as Менеджер
    participant GS as GenerationService
    participant R as Renderer
    participant REP as Repository
    participant UI as MainWindow
    M->>UI: «Сформировать»
    UI->>GS: generate(template_id, requisites, "docx")
    GS->>R: render_docx(template, context, temp_path)
    R-->>GS: PermissionError (папка только для чтения)
    GS->>REP: save_generation(record error, requisites)
    REP-->>GS: id записи
    GS-->>UI: GenerationResult(error, message)
    UI-->>M: «Нет доступа к папке вывода», запись со статусом error в истории
```
