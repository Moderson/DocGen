"""Замер производительности (день 15). Запуск: python tools/bench_day15.py

Измеряет: сборку строк истории на большом объёме, полную генерацию DOCX и проверку валидации.
Результаты сравниваются до и после оптимизации (см. docs/refactoring_day15.md).
"""
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.infrastructure.repository import Repository  # noqa: E402
from src.models import GenerationRecord  # noqa: E402
from src.services import template_registry, validation_service as vs  # noqa: E402
from src.services.generation_service import GenerationService  # noqa: E402
from src.ui.presenter import Presenter  # noqa: E402

N_HISTORY = 5000
REPEAT = 5
VALUES = {
    "doc_number": "Д-2026/050", "doc_date": "26.11.2026", "customer_name": "Бенчмарк",
    "inn_customer": "7707083893", "inn_contractor": "500100732259", "works": "Работы",
    "amount": "1000,00", "deadline": "10.12.2026", "address": "",
}


def timed(fn, repeat=REPEAT):
    samples = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000)
    return statistics.median(samples)


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    templates = tmp / "templates"
    shutil.copytree(config.TEMPLATES_DIR, templates)
    for f in templates.iterdir():
        f.chmod(0o644)
    repo = Repository(tmp / "bench.db")
    template_registry.seed(repo, templates)

    # История: N записей в базе
    base_time = datetime(2026, 11, 1, 9, 0, 0)
    for i in range(N_HISTORY):
        rec = GenerationRecord(template_id="contract_repair", doc_number=f"Д-{i}",
                               doc_date="2026-11-01", created_at=(base_time + timedelta(minutes=i)).isoformat(),
                               operator="bench", output_format="docx", status="ok", output_path=f"/x/{i}.docx")
        repo.create_generation(rec, {"amount": "1.00"})
    presenter = Presenter(GenerationService(repo, templates, tmp / "out", "bench"),
                          repo.list_active_templates(), repo.list_generations)
    # Как экран показывал историю до оптимизации: два отдельных вызова, два чтения базы
    history_two_reads_ms = timed(lambda: (presenter.history_rows(), presenter.history_empty_message()))
    # Как экран показывает историю сейчас: один вызов history_view, одно чтение
    history_one_read_ms = timed(lambda: presenter.history_view())

    # Генерация DOCX (полный цикл, включая рендер и запись в историю)
    service = GenerationService(repo, templates, tmp / "gen", "bench")
    gen_ms = timed(lambda: service.generate("contract_repair", VALUES, "docx"), repeat=3)

    # Валидация формы
    validate_ms = timed(lambda: vs.validate(VALUES), repeat=50)

    repo.close()
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"История, {N_HISTORY} записей, два чтения базы (до): {history_two_reads_ms:.1f} мс")
    print(f"История, {N_HISTORY} записей, одно чтение базы (после): {history_one_read_ms:.1f} мс")
    print(f"Генерация DOCX, полный цикл: {gen_ms:.1f} мс")
    print(f"Валидация формы: {validate_ms:.3f} мс")


if __name__ == "__main__":
    main()
