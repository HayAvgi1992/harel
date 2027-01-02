import json

import pytest
from anthropic import transform_schema
from pydantic import ValidationError

from priorauth.schemas import (
    ClinicalSummary,
    DocumentFacts,
    Patient,
    Recommendation,
    Request,
    ReviewResult,
    Status,
)

REVIEW = Recommendation(status=Status.MANUAL_REVIEW, reason="Missing data.")


def empty_answer():
    """An LLM answer for a document that states nothing we look for."""
    properties = DocumentFacts.model_json_schema()["properties"]
    return {name: [] if spec.get("type") == "array" else None for name, spec in properties.items()}


def objects_in(schema):
    """Yield every object schema found anywhere inside a JSON schema."""
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            yield schema
        for child in schema.values():
            yield from objects_in(child)
    elif isinstance(schema, list):
        for child in schema:
            yield from objects_in(child)


def test_output_has_the_required_keys_first_then_the_added_sections():
    output = json.loads(ReviewResult(recommendation=REVIEW).model_dump_json())

    assert list(output) == [
        "case_id",
        "patient",
        "request",
        "clinical_summary",
        "recommendation",
        "non_critical_gaps",
        "checks",
        "extracted_details",
    ]
    assert list(output["patient"]) == ["name", "date_of_birth", "mrn"]
    assert list(output["request"]) == ["procedure", "cpt_codes", "requested_date"]
    assert list(output["clinical_summary"]) == [
        "finding",
        "nodule_size",
        "lung_rads",
        "suv_max",
        "fev1_percent",
        "dlco_percent",
        "coagulation_status",
    ]
    assert list(output["recommendation"]) == ["status", "reason"]


def test_missing_output_values_are_null():
    output = json.loads(ReviewResult(recommendation=REVIEW).model_dump_json())

    assert output["case_id"] is None
    assert set(output["patient"].values()) == {None}
    assert set(output["clinical_summary"].values()) == {None}


def test_output_dates_and_numbers_use_the_required_format():
    text = ReviewResult(
        patient=Patient(date_of_birth="1960-01-31"),
        request=Request(requested_date="2030-06-01"),
        clinical_summary=ClinicalSummary(suv_max=3.7, fev1_percent=70.0),
        recommendation=REVIEW,
    ).model_dump_json()

    assert '"date_of_birth":"1960-01-31"' in text
    assert '"requested_date":"2030-06-01"' in text
    assert '"suv_max":3.7' in text
    assert '"fev1_percent":70,' in text


def test_unknown_status_is_rejected():
    with pytest.raises(ValidationError):
        Recommendation(status="DENY", reason="There is no denial path.")


def test_facts_accept_an_answer_where_nothing_was_found():
    facts = DocumentFacts.model_validate(empty_answer())

    assert facts.lung_rads is None
    assert facts.lab_results == []


def test_facts_keep_each_value_with_its_quote_and_page():
    cited = {"quote": "Lung-RADS Category: 4A", "page": 2, "value": "4A"}

    facts = DocumentFacts.model_validate(empty_answer() | {"lung_rads": cited})

    assert facts.lung_rads.model_dump() == cited


@pytest.mark.parametrize(
    "change",
    [
        {"lung_rads": {"value": "4A"}},
        {"nodule_lobe": {"quote": "upper area", "page": 1, "value": "upper area"}},
        {"decision": "APPROVE"},
    ],
    ids=["value without a quote", "lobe outside the fixed list", "unknown field"],
)
def test_facts_reject_an_invalid_answer(change):
    with pytest.raises(ValidationError):
        DocumentFacts.model_validate(empty_answer() | change)


def test_facts_reject_an_answer_with_a_skipped_field():
    answer = empty_answer()
    del answer["lung_rads"]

    with pytest.raises(ValidationError, match="lung_rads"):
        DocumentFacts.model_validate(answer)


def test_facts_schema_fits_the_api_limits():
    schema = transform_schema(DocumentFacts)

    for item in objects_in(schema):
        assert item["additionalProperties"] is False
        assert set(item["required"]) == set(item["properties"])
    # Models up to Claude 5.5, including our zero-data-retention option, allow 16 (DECISIONS §5).
    assert json.dumps(schema).count('"anyOf"') <= 16
