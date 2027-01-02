"""Command line interface: `python -m priorauth <case_dir> [--output FILE]` (DECISIONS §2)."""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from priorauth.clinical_rules import ClinicalRulesError
from priorauth.service import review_case

EXIT_OK = 0
EXIT_UNEXPECTED_ERROR = 1
# Same code argparse uses for invalid arguments.
EXIT_BAD_INPUT = 2

logger = logging.getLogger(__name__)


class InputError(ValueError):
    """The command line arguments point at something unusable."""


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the process exit code."""
    args = _parse_args(argv)
    # Logs go to stderr, so stdout holds only the result JSON.
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    try:
        documents = _find_documents(args.case_dir)
        if args.output is not None:
            _check_output_path(args.output)
        result = review_case(documents)
        _write_result(result.model_dump_json(indent=2), args.output)
    except InputError as error:
        print(f"Error: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except ClinicalRulesError as error:
        logger.error("Run stopped: invalid clinical rules")
        print(f"Error: {error}", file=sys.stderr)
        return EXIT_UNEXPECTED_ERROR
    except Exception as error:
        # Only the type is logged: an exception message could contain patient data.
        logger.error("Run stopped: unexpected %s", type(error).__name__)
        print("Error: the review failed unexpectedly.", file=sys.stderr)
        return EXIT_UNEXPECTED_ERROR
    return EXIT_OK


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m priorauth",
        description="Review a prior-authorization case and return a recommendation as JSON.",
    )
    parser.add_argument("case_dir", type=Path, help="folder with the case's PDF documents")
    parser.add_argument(
        "--output", type=Path, metavar="FILE", help="write the JSON to FILE instead of stdout"
    )
    return parser.parse_args(argv)


def _find_documents(case_dir: Path) -> list[Path]:
    if not case_dir.is_dir():
        raise InputError(f"case folder not found: {case_dir}")
    try:
        documents = sorted(
            path for path in case_dir.iterdir() if path.is_file() and path.suffix.lower() == ".pdf"
        )
    except OSError as error:
        raise InputError(f"cannot read case folder: {case_dir}") from error
    if not documents:
        raise InputError(f"no PDF documents in case folder: {case_dir}")
    return documents


def _check_output_path(output: Path) -> None:
    """Catch a bad output path before the review runs, not after."""
    if output.is_dir():
        raise InputError(f"output path is a folder, not a file: {output}")
    if not output.parent.is_dir():
        raise InputError(f"output folder not found: {output.parent}")


def _write_result(result_json: str, output: Path | None) -> None:
    if output is None:
        print(result_json)
        return
    try:
        output.write_text(result_json + "\n", encoding="utf-8")
    except OSError as error:
        raise InputError(f"cannot write output file: {output}") from error


if __name__ == "__main__":
    sys.exit(main())
