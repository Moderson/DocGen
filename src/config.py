"""Настройки путей. Значения берутся из config.ini (в Git не попадает) или из значений по умолчанию."""
from pathlib import Path
import configparser

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = ROOT / "templates"
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "app.db"
OUTPUT_DIR = ROOT / "output"


def load_output_dir() -> Path:
    """Папка вывода из config.ini, если файл есть; иначе OUTPUT_DIR."""
    cfg_path = ROOT / "config.ini"
    if not cfg_path.exists():
        return OUTPUT_DIR
    parser = configparser.ConfigParser()
    parser.read(cfg_path, encoding="utf-8")
    return Path(parser.get("paths", "output_dir", fallback=str(OUTPUT_DIR)))


def ensure_dirs() -> None:
    """Создаёт служебные папки, если их нет."""
    DATA_DIR.mkdir(exist_ok=True)
    load_output_dir().mkdir(parents=True, exist_ok=True)
