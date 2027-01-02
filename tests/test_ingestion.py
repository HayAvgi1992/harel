import logging

import pytest
from pdf_builder import build_pdf

from priorauth.ingestion import Page, read_documents


def test_document_is_read_page_by_page(tmp_path):
    path = build_pdf(tmp_path / "ct.pdf", ["CT CHEST REPORT\nNodule: 12 mm", "IMPRESSION"])

    [document] = read_documents([path])

    assert document.name == "ct.pdf"
    assert document.unreadable_reason is None
    assert document.pages == (Page(1, "CT CHEST REPORT\nNodule: 12 mm"), Page(2, "IMPRESSION"))


def _corrupt(path):
    path.write_bytes(b"this is not a PDF")


def _truncated(path):
    content = build_pdf(path, ["LABORATORY RESULTS"]).read_bytes()
    path.write_bytes(content[: len(content) // 2])


def _protected(path):
    build_pdf(path, ["LABORATORY RESULTS"], password="secret")


def _image_only(path):
    build_pdf(path, ["", ""])


@pytest.mark.parametrize(
    ("make_file", "reason"),
    [
        (_corrupt, "damaged"),
        (_truncated, "damaged"),
        (_protected, "protected"),
        (_image_only, "no text layer"),
    ],
)
def test_unreadable_document_is_marked_and_the_others_still_load(tmp_path, make_file, reason):
    bad = tmp_path / "labs.pdf"
    make_file(bad)
    good = build_pdf(tmp_path / "notes.pdf", ["CLINICAL NOTES"])

    unreadable, readable = read_documents([bad, good])

    assert unreadable.name == "labs.pdf"
    assert unreadable.pages == ()
    assert reason in unreadable.unreadable_reason
    assert readable.pages == (Page(1, "CLINICAL NOTES"),)


def test_page_without_text_keeps_the_numbering_and_is_logged(tmp_path, caplog):
    path = build_pdf(tmp_path / "scan.pdf", ["First", "", "Third"])

    [document] = read_documents([path])

    assert document.pages == (Page(1, "First"), Page(2, ""), Page(3, "Third"))
    assert "Document 1 of 1 has no text on page(s) [2]" in caplog.text


def test_logs_show_progress_without_document_text_or_file_names(tmp_path, caplog):
    good = build_pdf(tmp_path / "Jane Fictional.pdf", ["Patient: Jane Fictional"])
    bad = tmp_path / "Jane Fictional labs.pdf"
    _corrupt(bad)

    with caplog.at_level(logging.DEBUG, logger="priorauth"):
        read_documents([good, bad])

    messages = [r.getMessage() for r in caplog.records if r.name.startswith("priorauth")]
    assert messages[0] == "Ingestion started: 2 document(s)"
    assert messages[-1] == "Ingestion stopped: 1 readable, 1 unreadable"
    assert "Fictional" not in " ".join(messages)
