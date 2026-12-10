"""Проверка скелета: пакеты импортируются, пути настроены, приложение запускается."""
import subprocess
import sys
from pathlib import Path

from src import config

ROOT = Path(__file__).resolve().parent.parent


def test_packages_import():
    import src.ui  # noqa: F401
    import src.services  # noqa: F401
    import src.infrastructure  # noqa: F401


def test_paths_are_inside_project():
    assert config.TEMPLATES_DIR == ROOT / "templates"
    assert config.DB_PATH.parent == ROOT / "data"


def test_check_mode_runs_without_window():
    result = subprocess.run(
        [sys.executable, "-m", "src", "--check"], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", timeout=60,
    )
    assert result.returncode == 0
    assert "Готово: шаблонов в реестре" in result.stdout
