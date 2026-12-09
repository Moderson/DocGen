"""Конвертация DOCX в PDF через LibreOffice (headless)."""
import shutil
import subprocess
import tempfile
from pathlib import Path


class PdfUnavailable(Exception):
    """LibreOffice не найден в системе."""


class PdfTimeout(Exception):
    """Конвертация не завершилась за отведённое время."""


class PdfError(Exception):
    """LibreOffice завершился с ошибкой."""


def find_soffice() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def convert_to_pdf(docx_path: Path, pdf_path: Path, timeout: int = 60) -> None:
    exe = find_soffice()
    if exe is None:
        raise PdfUnavailable("LibreOffice не найден")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(
                [exe, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(docx_path)],
                timeout=timeout, check=True, capture_output=True,
            )
        except subprocess.TimeoutExpired as exc:
            raise PdfTimeout("Таймаут конвертации в PDF") from exc
        except subprocess.CalledProcessError as exc:
            raise PdfError("Ошибка LibreOffice при конвертации") from exc
        produced = Path(tmp) / (docx_path.stem + ".pdf")
        if not produced.exists():
            raise PdfError("LibreOffice не создал PDF")
        shutil.move(str(produced), str(pdf_path))
