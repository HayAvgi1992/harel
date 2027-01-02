import json
import logging
from dataclasses import replace
from datetime import date

import pytest
from fake_llm import make_facts

from priorauth import config
from priorauth.clinical_rules import load_clinical_rules
from priorauth.consistency import check_consistency
from priorauth.decision import decide
from priorauth.extraction import ExtractedDocument
from priorauth.identity import Identity
from priorauth.ingestion import Document, Page
from priorauth.report import build_report
from priorauth.schemas import DocumentFacts

PATIENT = Identity("Jane Q. Riverstone", date(1960, 4, 9), "556677", "PA-2031-000111")


def _cited(value, quote="quote"):
    return {"value": value, "quote": quote, "page": 1}


def _lab(test, value, reference_range):
    return _cited({"test": test, "value": value, "reference_range": reference_range})


FACTS = {
    "form": {
        "document_type": _cited("prior_authorization_request"),
        "requesting_physician": _cited("Omar Vale, MD"),
        "facility": _cited("Northlake Hospital"),
        "procedure": _cited("Robotic bronchoscopy with biopsy"),
        "cpt_codes": [_cited("31629"), _cited("31632"), _cited("77012")],
        "diagnoses": [_cited("R91.1 Solitary pulmonary nodule")],
        "requested_date": _cited("2031-05-20"),
        "stated_age": _cited(70),
        "nodule_dimensions_mm": _cited([14]),
        "pet_ct_findings": [_cited("FDG-avid nodule")],
        "suv_max": _cited(3.1),
    },
    "notes": {
        "document_type": _cited("clinical_notes"),
        "malignancy_risks": [_cited({"model": "Brock", "percent": 41})],
        "fev1_percent": _cited(75),
        "procedure_rationale": _cited(
            "The lesion is peripheral", "Peripheral lesion\nreached through the airways."
        ),
    },
    "ct": {
        "document_type": _cited("ct_report"),
        "nodule_lobe": _cited("left upper lobe"),
        "nodule_dimensions_mm": _cited([14, 11.5]),
        "nodule_characteristics": [_cited("lobulated margins")],
        "lung_rads": _cited("4A"),
        "tissue_sampling_recommended": _cited(True),
    },
    "labs": {
        "document_type": _cited("laboratory_results"),
        "lab_results": [
            _lab("PT", 12.0, "11.0-13.5"),
            _lab("INR", 1.0, "0.9-1.1"),
            _lab("PTT", 30.0, "25.0-35.0"),
        ],
    },
    "pft": {
        "document_type": _cited("pulmonary_function_test"),
        "fev1_percent": _cited(71),
        "dlco_percent": _cited(64),
        "can_tolerate_procedure": _cited(True),
    },
}


def _report(identities=None, dropped=None, pages=None, unreviewed=(), **changes):
    """The report of a case shaped like the sample. `changes` override facts by document."""
    dropped, pages = dropped or {}, pages or {}
    documents = [Document(f"{name}.pdf", pages.get(name, (Page(1, "text"),))) for name in FACTS]
    extracted = [
        ExtractedDocument(f"{name}.pdf", missing_reason="the file has no text layer")
        if name in unreviewed
        else ExtractedDocument(
            f"{name}.pdf",
            make_facts(**(facts | changes.get(name, {}))),
            dropped_fields=dropped.get(name, ()),
        )
        for name, facts in FACTS.items()
    ]
    identities = identities or [PATIENT] * len(extracted)
    rules = load_clinical_rules()
    discrepancies = check_consistency(extracted, identities, rules)
    decision = decide(extracted, identities, discrepancies, rules)
    return build_report(documents, extracted, identities, discrepancies, decision, rules)


def _gaps(result):
    return [gap.code for gap in result.non_critical_gaps]


SAMPLE_GAPS = ["AGE_MISMATCH", "ADDITIONAL_LOBE_UNEXPLAINED", "PET_CT_REPORT_MISSING"]


def test_required_keys_of_an_approved_case():
    output = json.loads(_report().model_dump_json())

    required = dict(list(output.items())[:5])
    reason = required["recommendation"].pop("reason")
    assert required == {
        "case_id": "PA-2031-000111",
        "patient": {
            "name": "Jane Q. Riverstone",
            "date_of_birth": "1960-04-09",
            "mrn": "556677",
        },
        "request": {
            "procedure": "Robotic bronchoscopy with biopsy",
            "cpt_codes": ["31629", "31632", "77012"],
            "requested_date": "2031-05-20",
        },
        "clinical_summary": {
            "finding": "Suspicious left upper lobe pulmonary nodule",
            "nodule_size": "14 x 11.5 mm",
            "lung_rads": "4A",
            "suv_max": 3.1,
            "fev1_percent": 71,
            "dlco_percent": 64,
            "coagulation_status": "Normal",
        },
        "recommendation": {"status": "APPROVE"},
    }
    assert reason == (
        "Suspicious left upper lobe pulmonary nodule (14 x 11.5 mm, Lung-RADS 4A), with a "
        "documented recommendation for tissue sampling. The documented reason for choosing the "
        "requested procedure (Robotic bronchoscopy with biopsy) refers to the lesion's "
        'location: "Peripheral lesion reached through the airways". Malignancy risk: Brock 41%. '
        "Pre-procedure tests show no clear contraindication (coagulation, lung function)."
    )


def test_added_sections_of_an_approved_case():
    result = _report()

    assert _gaps(result) == SAMPLE_GAPS
    assert [(check.id, check.passed) for check in result.checks] == [
        ("C1", True),
        ("C2", True),
        ("C3", True),
        ("C4", True),
    ]
    assert all(check.citations for check in result.checks)
    assert result.extracted_details.model_dump() == {
        "requesting_physician": "Omar Vale, MD",
        "facility": "Northlake Hospital",
        "diagnoses": ["R91.1 Solitary pulmonary nodule"],
        "nodule_characteristics": ["lobulated margins"],
        "pet_ct_findings": ["FDG-avid nodule"],
        "malignancy_risks": [{"model": "Brock", "percent": 41}],
        "procedure_rationale": "The lesion is peripheral",
    }


def test_manual_review_reason_lists_every_failure():
    result = _report(ct={"lung_rads": _cited("3")}, pft={"can_tolerate_procedure": None})

    assert result.recommendation.status == "MANUAL_REVIEW"
    reason = result.recommendation.reason
    assert reason.startswith("Manual review is needed: ")
    assert "Lung-RADS 3 (ct.pdf) isn't in the suspicious set" in reason
    assert "the conclusion that the patient can tolerate the procedure is missing" in reason
    assert "no clear contraindication" not in reason
    assert result.clinical_summary.finding == "Left upper lobe pulmonary nodule"


def test_case_without_a_nodule_has_no_finding_or_size():
    nothing = {"nodule_lobe": None, "nodule_dimensions_mm": None}
    result = _report(ct=nothing, form=nothing)

    assert result.recommendation.status == "MANUAL_REVIEW"
    assert result.clinical_summary.finding is None
    assert result.clinical_summary.nodule_size is None


def test_material_discrepancy_is_in_the_reason_and_not_a_gap():
    result = _report(notes={"nodule_lobe": _cited("right upper lobe")})

    assert "the nodule's lobe differs between documents" in result.recommendation.reason
    assert "NODULE_LOBE_MISMATCH" not in _gaps(result)


def test_patient_is_null_when_documents_name_different_patients():
    other = replace(PATIENT, name="John Doe")
    result = _report(identities=[PATIENT] * 4 + [other])

    assert result.recommendation.status == "MANUAL_REVIEW"
    assert result.patient.name is None
    assert result.patient.mrn == "556677"


@pytest.mark.parametrize(
    "case_numbers",
    [[None] * 5, ["PA-1", "PA-2", None, None, None]],
    ids=["missing", "different"],
)
def test_unknown_case_number_is_a_gap(case_numbers):
    result = _report(identities=[replace(PATIENT, case_number=item) for item in case_numbers])

    assert result.case_id is None
    assert _gaps(result) == [*SAMPLE_GAPS, "CASE_NUMBER_UNKNOWN"]


def test_missing_optional_fact_is_null_and_a_gap():
    result = _report(pft={"dlco_percent": None})

    assert result.recommendation.status == "APPROVE"
    assert result.clinical_summary.dlco_percent is None
    assert result.non_critical_gaps[-1].description == "no document states the DLCO"


def test_dropped_value_the_decision_does_not_need_is_one_gap():
    result = _report(pft={"dlco_percent": None}, dropped={"pft": ("dlco_percent",)})

    assert result.recommendation.status == "APPROVE"
    assert _gaps(result) == [*SAMPLE_GAPS, "UNVERIFIED_VALUE_DROPPED"]
    assert "DLCO in pft.pdf" in result.non_critical_gaps[-1].description


def test_dropped_value_the_decision_needs_is_in_the_reason_and_not_a_gap():
    result = _report(ct={"lung_rads": None}, dropped={"ct": ("lung_rads",)})

    assert result.recommendation.status == "MANUAL_REVIEW"
    assert "an unverified value was dropped in ct.pdf" in result.recommendation.reason
    assert _gaps(result) == SAMPLE_GAPS


def test_page_without_text_is_a_gap_naming_the_document_and_page():
    result = _report(pages={"notes": (Page(1, "text"), Page(2, " \n"))})

    assert result.recommendation.status == "APPROVE"
    assert _gaps(result) == [*SAMPLE_GAPS, "PAGE_WITHOUT_TEXT"]
    assert "page 2 of notes.pdf" in result.non_critical_gaps[-1].description


def test_document_that_was_not_reviewed_is_reported_once():
    result = _report(pages={"labs": (Page(1, ""), Page(2, "text"))}, unreviewed=("labs",))

    assert "DOCUMENT_NOT_REVIEWED" in _gaps(result)
    assert "PAGE_WITHOUT_TEXT" not in _gaps(result)


def test_codes_mentioned_only_outside_the_form_are_not_reported_as_requested():
    result = _report(form={"cpt_codes": []}, notes={"cpt_codes": [_cited("31629")]})

    assert result.request.cpt_codes == []


def test_every_fact_has_a_label():
    assert set(config.Report.FACT_LABELS) == set(DocumentFacts.model_fields)


def test_logs_contain_codes_only(caplog):
    with caplog.at_level(logging.DEBUG, logger="priorauth.report"):
        _report()

    assert "AGE_MISMATCH" in caplog.text
    for private in ("Riverstone", "556677", "PA-2031", "ct.pdf", "4A"):
        assert private not in caplog.text
