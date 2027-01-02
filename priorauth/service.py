"""Core entry point: runs the review pipeline for one case (DECISIONS §2)."""

import logging
from collections.abc import Sequence
from pathlib import Path

from priorauth.clinical_rules import load_clinical_rules
from priorauth.schemas import Recommendation, ReviewResult, Status

logger = logging.getLogger(__name__)


def review_case(documents: Sequence[Path]) -> ReviewResult:
    """Review one case from its PDF documents and return the result.

    Placeholder until the pipeline is wired in Story 1.9. It returns MANUAL_REVIEW so that
    an unfinished build can never approve a request.
    """
    logger.info("Review started: %d document(s)", len(documents))
    # Loaded first, so broken rules stop the run before any document is read.
    load_clinical_rules()
    result = ReviewResult(
        recommendation=Recommendation(
            status=Status.MANUAL_REVIEW,
            reason="Placeholder result: the review pipeline is not implemented yet.",
        )
    )
    logger.info("Review stopped: completed with status %s", result.recommendation.status)
    return result
