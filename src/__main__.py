"""Точка входа: python -m src. На этапе скелета — проверка запуска (hello-world)."""
import sys

from src import config


def main() -> int:
    config.ensure_dirs()
    print("Генератор документов по шаблонам: скелет запущен.")
    print(f"Папка шаблонов: {config.TEMPLATES_DIR}")
    print(f"База данных: {config.DB_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
