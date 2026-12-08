"""Тесты CRUD хранилища (день 7). Используется временная база."""
import pytest

from src.infrastructure.repository import Repository
from src.models import GenerationRecord, Template


@pytest.fixture
def repo(tmp_path):
    r = Repository(tmp_path / "test.db")
    r.create_template(Template(id="contract_repair", name="Договор на ремонт",
                               doc_type="contract", file_name="contract.docx",
                               sha256="abc"))
    yield r
    r.close()


def _record(status="ok"):
    return GenerationRecord(template_id="contract_repair", doc_number="Д-1",
                            doc_date="2026-11-26", created_at="2026-11-26T10:00:00",
                            operator="user", output_format="docx", status=status)


def test_create_and_read_generation(repo):
    gen_id = repo.create_generation(_record(), {"amount": "15000.50", "inn_customer": "500100732259"})
    rec, values = repo.get_generation(gen_id)
    assert rec.doc_number == "Д-1" and rec.status == "ok"
    assert values == {"amount": "15000.50", "inn_customer": "500100732259"}


def test_list_generations_newest_first(repo):
    first = repo.create_generation(_record(), {})
    second = repo.create_generation(_record(), {})
    assert [r.id for r in repo.list_generations()] == [second, first]


def test_update_status_to_error(repo):
    gen_id = repo.create_generation(_record(), {})
    repo.update_status(gen_id, "error", None, "Нет доступа к папке вывода")
    rec, _ = repo.get_generation(gen_id)
    assert rec.status == "error" and rec.error_message == "Нет доступа к папке вывода"


def test_delete_generation_removes_requisites(repo):
    gen_id = repo.create_generation(_record(), {"amount": "1.00"})
    repo.delete_generation(gen_id)
    assert repo.get_generation(gen_id) is None
    count = repo.conn.execute("SELECT COUNT(*) FROM rekvizity").fetchone()[0]
    assert count == 0


def test_templates_have_no_update_or_delete(repo):
    assert not hasattr(repo, "update_template")
    assert not hasattr(repo, "delete_template")
    assert repo.get_template("contract_repair").name == "Договор на ремонт"


def test_invalid_status_rejected_by_database(repo):
    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):
        repo.create_generation(_record(status="unknown"), {})
