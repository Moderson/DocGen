"""Проверка скелета: пакеты импортируются, пути настроены, приложение запускается."""
import os
import subprocess
import sys
from pathlib import Path

from src import config

ROOT = Path(__file__).resolve().parent.parent


def test_packages_import():
    import importlib
    for name in ("src.ui", "src.infrastructure", "src.services"):
        assert importlib.import_module(name) is not None


def test_paths_are_inside_project():
    assert config.TEMPLATES_DIR == ROOT / "templates"
    assert config.DB_PATH.parent == ROOT / "data"


def test_check_mode_runs_without_window():
    env = {**os.environ, "PYTHONUTF8": "1"}
    result = subprocess.run(
        [sys.executable, "-m", "src", "--check"], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", timeout=60, env=env,
    )
    assert result.returncode == 0
    assert "Готово: шаблонов в реестре" in result.stdout
