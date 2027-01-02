"""Reads the case's PDF documents into text, page by page (DECISIONS §4)."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Page:
    number: int
    text: str


@dataclass(frozen=True)
class Document:
    """One case document. An unreadable one has no pages and says why."""

    name: str
    pages: tuple[Page, ...] = ()
    unreadable_reason: str | None = None


def read_documents(paths: Sequence[Path]) -> list[Document]:
    """Read every document, in order. An unreadable one is marked, never raised."""
    logger.info("Ingestion started: %d document(s)", len(paths))
    documents = []
    for position, path in enumerate(paths, start=1):
        document = _read_document(path)
        documents.append(document)
        _log_document(document, f"Document {position} of {len(paths)}")

    unreadable = sum(document.unreadable_reason is not None for document in documents)
    logger.info(
        "Ingestion stopped: %d readable, %d unreadable", len(documents) - unreadable, unreadable
    )
    return documents


def _read_document(path: Path) -> Document:
    try:
        with pdfplumber.open(path) as pdf:
            pages = tuple(Page(page.page_number, page.extract_text()) for page in pdf.pages)
    # A damaged PDF can fail with almost any error type, and none may abort the review.
    except Exception as error:
        # The error's message could contain document content, so only its type is logged.
        logger.warning("Reading a document failed: %s", type(error).__name__)
        return Document(
            path.name, unreadable_reason="the file is damaged, protected or can't be opened"
        )
    if not any(page.text.strip() for page in pages):
        return Document(path.name, unreadable_reason="the file has no text layer")
    return Document(path.name, pages)


def _log_document(document: Document, label: str) -> None:
    # Identified by position: a file name could contain the patient's name.
    if document.unreadable_reason is not None:
        logger.warning("%s is unreadable: %s", label, document.unreadable_reason)
        return
    without_text = [page.number for page in document.pages if not page.text.strip()]
    logger.info("%s read: %d page(s)", label, len(document.pages))
    if without_text:
        logger.warning("%s has no text on page(s) %s", label, without_text)
