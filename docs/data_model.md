# Модель данных (день 4)

Хранилище — SQLite, файл в каталоге данных (`data/app.db`, в Git не попадает).

## 1. Сущности

- **Template** — шаблон документа. Данные реестра, сам файл лежит в templates/.
- **Generation** — одна генерация документа, она же запись истории.
- **Rekvizity** — значения реквизитов конкретной генерации. Хранятся по одному полю на строку, поэтому по ним можно искать и проверять.

История — это не отдельная таблица, а представление (VIEW) поверх Generation.

## 2. ER-диаграмма

```mermaid
erDiagram
    TEMPLATE ||--o{ GENERATION : "используется в"
    GENERATION ||--o{ REKVIZITY : "содержит"

    TEMPLATE {
        TEXT id PK
        TEXT name
        TEXT doc_type
        TEXT file_name
        TEXT sha256
        INTEGER is_active
    }
    GENERATION {
        INTEGER id PK
        TEXT template_id FK
        TEXT doc_number
        TEXT doc_date
        TEXT created_at
        TEXT operator
        TEXT output_format
        TEXT output_path
        TEXT status
        TEXT error_message
    }
    REKVIZITY {
        INTEGER id PK
        INTEGER generation_id FK
        TEXT field_name
        TEXT field_value
    }
```

## 3. Таблицы

**template**

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | TEXT | PRIMARY KEY | код шаблона, например `contract_repair` |
| name | TEXT | NOT NULL | название для списка |
| doc_type | TEXT | NOT NULL, CHECK IN ('contract','act') | вид документа |
| file_name | TEXT | NOT NULL | имя файла в templates/ |
| sha256 | TEXT | NOT NULL | контрольная сумма файла |
| is_active | INTEGER | NOT NULL, CHECK IN (0,1), DEFAULT 1 | показывать ли в списке |

**generation**

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | |
| template_id | TEXT | NOT NULL, FK → template.id | |
| doc_number | TEXT | NOT NULL | номер документа из формы |
| doc_date | TEXT | NOT NULL | дата документа, формат YYYY-MM-DD |
| created_at | TEXT | NOT NULL | дата и время генерации, ISO 8601 |
| operator | TEXT | NOT NULL | имя пользователя Windows |
| output_format | TEXT | NOT NULL, CHECK IN ('docx','pdf') | формат файла |
| output_path | TEXT | NULL | путь к файлу; NULL при ошибке |
| status | TEXT | NOT NULL, CHECK IN ('ok','error') | результат |
| error_message | TEXT | NULL | текст ошибки при status = 'error' |

Индексы: по created_at (история сортируется по дате) и по doc_number (поиск).

**rekvizity**

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | |
| generation_id | INTEGER | NOT NULL, FK → generation.id, ON DELETE CASCADE | |
| field_name | TEXT | NOT NULL | ключ, например `inn_customer`, `amount` |
| field_value | TEXT | NOT NULL | значение в виде текста |

Ограничение UNIQUE (generation_id, field_name): одно значение на поле в генерации.

Суммы хранятся в field_value строкой с точкой, например `15000.50`. Для расчётов их переводят в Decimal, а не в float.

## 4. Представление истории

```sql
CREATE VIEW v_history AS
SELECT g.id, g.created_at, g.doc_number, g.doc_date,
       t.name AS template_name, g.output_format, g.output_path,
       g.status, g.error_message, g.operator
FROM generation g
JOIN template t ON t.id = g.template_id
ORDER BY g.created_at DESC;
```

## 5. Изменения относительно черновика

В прошлом варианте реквизиты хранились одной JSON-строкой. Теперь они вынесены в таблицу rekvizity, потому что по ним нужен поиск в истории и проверка по полям. Поле requisites_json удалено.
