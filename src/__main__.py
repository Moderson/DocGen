"""Точка входа: python -m src. Открывает окно приложения."""
import sys

from src import config
from src.infrastructure.logging_setup import setup_logging
from src.infrastructure.repository import Repository
from src.services import template_registry
from src.services.generation_service import GenerationService


def main(argv: list[str]) -> int:
    config.ensure_dirs()
    setup_logging()
    repo = Repository(config.DB_PATH)
    template_registry.seed(repo, config.TEMPLATES_DIR)
    template_registry.protect_templates(config.TEMPLATES_DIR)
    if "--check" in argv:
        # Проверка без окна: база и шаблоны готовы, интерфейс не открывается.
        print(f"Готово: шаблонов в реестре {len(repo.list_active_templates())}")
        repo.close()
        return 0
    from src.infrastructure.exchange_adapter import ExchangeAdapter
    exchange = ExchangeAdapter(config.DATA_DIR / "exchange")
    service = GenerationService(repo, config.TEMPLATES_DIR, config.load_output_dir(), operator="user",
                                exchange=exchange)
    from src.ui.main_window import MainWindow
    from src.ui.presenter import Presenter
    window = MainWindow(Presenter(service, repo.list_active_templates(), repo.list_generations))
    try:
        window.mainloop()
    finally:
        repo.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
