"""Core entry point: runs the review pipeline for one case (DECISIONS §2)."""

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def review_case(documents: Sequence[Path]) -> dict[str, Any]:
    """Review one case from its PDF documents and return the result.

    Placeholder until the pipeline is wired in Story 1.9. It returns MANUAL_REVIEW so that
    an unfinished build can never approve a request.
    """
    logger.info("Review started: %d document(s)", len(documents))
    result = {
        "case_id": None,
        "patient": {"name": None, "date_of_birth": None, "mrn": None},
        "request": {"procedure": None, "cpt_codes": [], "requested_date": None},
        "clinical_summary": {
            "finding": None,
            "nodule_size": None,
            "lung_rads": None,
            "suv_max": None,
            "fev1_percent": None,
            "dlco_percent": None,
            "coagulation_status": None,
        },
        "recommendation": {
            "status": "MANUAL_REVIEW",
            "reason": "Placeholder result: the review pipeline is not implemented yet.",
        },
    }
    logger.info("Review stopped: completed with status %s", result["recommendation"]["status"])
    return result
