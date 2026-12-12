"""Реестр шаблонов: регистрирует шаблоны из templates/ и проверяет их контрольную сумму."""
import hashlib
from pathlib import Path

from src.infrastructure.repository import Repository
from src.models import Template

REGISTRY = [
    {"id": "contract_repair", "name": "Договор на ремонт", "doc_type": "contract",
     "file_name": "contract_repair.docx"},
    {"id": "act_repair", "name": "Акт выполненных работ", "doc_type": "act",
     "file_name": "act_repair.docx"},
]


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed(repo: Repository, templates_dir: Path) -> None:
    """Добавляет в базу шаблоны из реестра, которых там ещё нет."""
    for item in REGISTRY:
        if repo.get_template(item["id"]) is None:
            path = templates_dir / item["file_name"]
            repo.create_template(Template(**item, sha256=sha256_of(path)))


def protect_templates(templates_dir: Path) -> None:
    """Только чтение для файлов шаблонов: защита на уровне файловой системы, а не только UI."""
    for item in REGISTRY:
        path = templates_dir / item["file_name"]
        if path.exists():
            path.chmod(0o444)
