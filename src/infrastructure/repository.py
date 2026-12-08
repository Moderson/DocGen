"""Хранилище SQLite. Шаблоны: только чтение и создание (загрузка реестра). Генерации: полный CRUD."""
import sqlite3
from pathlib import Path

from src.models import GenerationRecord, Template

SCHEMA = """
CREATE TABLE IF NOT EXISTS template (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    doc_type TEXT NOT NULL CHECK (doc_type IN ('contract', 'act')),
    file_name TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS generation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id TEXT NOT NULL REFERENCES template(id),
    doc_number TEXT NOT NULL,
    doc_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    operator TEXT NOT NULL,
    output_format TEXT NOT NULL CHECK (output_format IN ('docx', 'pdf')),
    output_path TEXT,
    status TEXT NOT NULL CHECK (status IN ('ok', 'error')),
    error_message TEXT
);
CREATE INDEX IF NOT EXISTS idx_generation_created ON generation(created_at);
CREATE INDEX IF NOT EXISTS idx_generation_number ON generation(doc_number);
CREATE TABLE IF NOT EXISTS rekvizity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    generation_id INTEGER NOT NULL REFERENCES generation(id) ON DELETE CASCADE,
    field_name TEXT NOT NULL,
    field_value TEXT NOT NULL,
    UNIQUE (generation_id, field_name)
);
"""


class Repository:
    def __init__(self, db_path: Path):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # --- шаблоны: только чтение и создание; изменения и удаления нет по требованию ---

    def create_template(self, t: Template) -> None:
        self.conn.execute(
            "INSERT INTO template (id, name, doc_type, file_name, sha256, is_active) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (t.id, t.name, t.doc_type, t.file_name, t.sha256, int(t.is_active)),
        )
        self.conn.commit()

    def get_template(self, template_id: str) -> Template | None:
        row = self.conn.execute("SELECT * FROM template WHERE id = ?", (template_id,)).fetchone()
        return _to_template(row) if row else None

    def list_active_templates(self) -> list[Template]:
        rows = self.conn.execute(
            "SELECT * FROM template WHERE is_active = 1 ORDER BY name"
        ).fetchall()
        return [_to_template(r) for r in rows]

    # --- генерации: create / read / update / delete ---

    def create_generation(self, rec: GenerationRecord, values: dict[str, str]) -> int:
        cur = self.conn.execute(
            "INSERT INTO generation (template_id, doc_number, doc_date, created_at, operator, "
            "output_format, output_path, status, error_message) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rec.template_id, rec.doc_number, rec.doc_date, rec.created_at, rec.operator,
             rec.output_format, rec.output_path, rec.status, rec.error_message),
        )
        gen_id = cur.lastrowid
        self.conn.executemany(
            "INSERT INTO rekvizity (generation_id, field_name, field_value) VALUES (?, ?, ?)",
            [(gen_id, k, v) for k, v in values.items()],
        )
        self.conn.commit()
        return gen_id

    def get_generation(self, gen_id: int) -> tuple[GenerationRecord, dict[str, str]] | None:
        row = self.conn.execute("SELECT * FROM generation WHERE id = ?", (gen_id,)).fetchone()
        if row is None:
            return None
        rows = self.conn.execute(
            "SELECT field_name, field_value FROM rekvizity WHERE generation_id = ?", (gen_id,)
        ).fetchall()
        return _to_record(row), {r["field_name"]: r["field_value"] for r in rows}

    def list_generations(self) -> list[GenerationRecord]:
        rows = self.conn.execute("SELECT * FROM generation ORDER BY created_at DESC, id DESC").fetchall()
        return [_to_record(r) for r in rows]

    def update_status(self, gen_id: int, status: str, output_path: str | None,
                      error_message: str | None) -> None:
        self.conn.execute(
            "UPDATE generation SET status = ?, output_path = ?, error_message = ? WHERE id = ?",
            (status, output_path, error_message, gen_id),
        )
        self.conn.commit()

    def delete_generation(self, gen_id: int) -> None:
        self.conn.execute("DELETE FROM generation WHERE id = ?", (gen_id,))
        self.conn.commit()


def _to_template(row) -> Template:
    return Template(id=row["id"], name=row["name"], doc_type=row["doc_type"],
                    file_name=row["file_name"], sha256=row["sha256"],
                    is_active=bool(row["is_active"]))


def _to_record(row) -> GenerationRecord:
    return GenerationRecord(id=row["id"], template_id=row["template_id"],
                            doc_number=row["doc_number"], doc_date=row["doc_date"],
                            created_at=row["created_at"], operator=row["operator"],
                            output_format=row["output_format"], status=row["status"],
                            output_path=row["output_path"], error_message=row["error_message"])
