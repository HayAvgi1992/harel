"""Builds fictional PDFs at test time, so no binary fixtures are committed (DECISIONS §8)."""

from collections.abc import Sequence
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


def build_pdf(path: Path, pages: Sequence[str], password: str | None = None) -> Path:
    """Write one PDF page per text. An empty text gives a page with a drawing and no text."""
    canvas = Canvas(str(path), pagesize=letter, encrypt=password)
    for text in pages:
        canvas.rect(36, 36, 100, 50)
        if text:
            lines = canvas.beginText(72, 720)
            lines.textLines(text)
            canvas.drawText(lines)
        canvas.showPage()
    canvas.save()
    return path
