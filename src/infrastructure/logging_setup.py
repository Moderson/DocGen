"""Логирование в файл data/app.log. Файл в Git не попадает."""
import logging

from src import config


def setup_logging() -> None:
    config.DATA_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        filename=config.DATA_DIR / "app.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )
