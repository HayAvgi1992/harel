import json
import subprocess
import sys

import pytest

import priorauth.__main__ as cli
from priorauth.clinical_rules import ClinicalRulesError
from priorauth.service import review_case


@pytest.fixture
def case_dir(tmp_path):
    folder = tmp_path / "case"
    folder.mkdir()
    (folder / "request.pdf").touch()
    return folder


def test_module_command_prints_only_json_to_stdout(case_dir):
    completed = subprocess.run(
        [sys.executable, "-m", "priorauth", str(case_dir)], capture_output=True, text=True
    )

    assert completed.returncode == 0
    assert json.loads(completed.stdout)["recommendation"]["status"] == "MANUAL_REVIEW"
    assert "Review started: 1 document(s)" in completed.stderr
    assert "Review stopped" in completed.stderr


def test_output_option_writes_the_file_instead_of_stdout(case_dir, tmp_path, capsys):
    output = tmp_path / "result.json"

    assert cli.main([str(case_dir), "--output", str(output)]) == 0

    assert json.loads(output.read_text(encoding="utf-8"))["recommendation"]
    assert capsys.readouterr().out == ""


def test_only_pdf_files_are_passed_to_the_review(case_dir, monkeypatch):
    (case_dir / "CT.PDF").touch()
    (case_dir / "notes.txt").touch()
    (case_dir / "folder.pdf").mkdir()
    received = []

    def recording_review(documents):
        received.extend(documents)
        return review_case(documents)

    monkeypatch.setattr(cli, "review_case", recording_review)

    assert cli.main([str(case_dir)]) == 0

    assert [path.name for path in received] == ["CT.PDF", "request.pdf"]


def test_missing_folder_fails_with_a_clear_message(tmp_path, capsys):
    assert cli.main([str(tmp_path / "nowhere")]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("Error: case folder not found:")
    assert "Traceback" not in captured.err


def test_folder_without_pdfs_fails_with_a_clear_message(tmp_path, capsys):
    (tmp_path / "notes.txt").touch()

    assert cli.main([str(tmp_path)]) == 2

    assert "Error: no PDF documents in case folder:" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("output", "message"),
    [("missing/result.json", "output folder not found"), ("case", "output path is a folder")],
)
def test_bad_output_path_fails_before_the_review_runs(
    case_dir, tmp_path, capsys, monkeypatch, output, message
):
    monkeypatch.setattr(cli, "review_case", lambda documents: pytest.fail("review was called"))

    assert cli.main([str(case_dir), "--output", str(tmp_path / output)]) == 2

    assert message in capsys.readouterr().err


def test_invalid_clinical_rules_fail_with_a_clear_message(case_dir, capsys, monkeypatch):
    def failing_review(documents):
        raise ClinicalRulesError("invalid clinical rules in rules.toml: bad value")

    monkeypatch.setattr(cli, "review_case", failing_review)

    assert cli.main([str(case_dir)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error: invalid clinical rules in rules.toml: bad value" in captured.err


def test_unexpected_error_does_not_leak_its_details(case_dir, capsys, caplog, monkeypatch):
    def failing_review(documents):
        raise RuntimeError("sensitive detail")

    monkeypatch.setattr(cli, "review_case", failing_review)

    assert cli.main([str(case_dir)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error: the review failed unexpectedly." in captured.err
    assert "RuntimeError" in caplog.text
    assert "sensitive detail" not in captured.err + caplog.text
