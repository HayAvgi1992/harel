"""Opt-in check that the real API accepts our schema and prompt, on a fictional document.

Run with credentials set: PRIORAUTH_LIVE_TESTS=1 pytest tests/test_live_extraction.py
"""

import os

import pytest
from anthropic import Anthropic

from priorauth.clinical_rules import load_clinical_rules
from priorauth.extraction import extract_facts, verify_facts
from priorauth.ingestion import Document, Page
from priorauth.settings import load_settings

pytestmark = pytest.mark.skipif(
    os.environ.get("PRIORAUTH_LIVE_TESTS") != "1", reason="set PRIORAUTH_LIVE_TESTS=1 to run"
)

CT_REPORT = Document(
    "ct.pdf",
    (
        Page(1, "CT CHEST REPORT\nPatient: [PATIENT] DOB: [DOB]\n71-year-old female."),
        Page(
            2,
            "FINDINGS: 14 x 11 mm solid nodule in the left upper lobe with lobulated margins.\n"
            "IMPRESSION: Lung-RADS Category: 4A. Tissue sampling is recommended.",
        ),
    ),
)


def test_real_api_accepts_the_schema_and_extracts_cited_facts():
    settings = load_settings()

    document_types = load_clinical_rules().document_types

    extracted = extract_facts([CT_REPORT], document_types, Anthropic(), settings)
    [verified] = verify_facts(extracted, [CT_REPORT], document_types)

    facts = verified.facts
    assert facts is not None, verified.missing_reason
    assert verified.dropped_fields == ()
    assert facts.document_type.value == "ct_report"
    assert facts.nodule_lobe.value == "left upper lobe"
    assert facts.nodule_dimensions_mm.value == [14, 11]
    assert facts.lung_rads.value == "4A"
    assert facts.tissue_sampling_recommended.value is True
    assert facts.fev1_percent is None
    assert facts.lab_results == []
