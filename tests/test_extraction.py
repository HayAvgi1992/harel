import logging
from threading import Barrier

import httpx2
import pytest
from anthropic import (
    APIConnectionError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    RateLimitError,
)
from fake_llm import FakeLLM, make_facts
from pydantic import ValidationError

from priorauth.extraction import ExtractedDocument, extract_facts, verify_facts
from priorauth.ingestion import Document, Page
from priorauth.schemas import DocumentFacts
from priorauth.settings import Settings

SETTINGS = Settings(model="test-model", effort="high")
DOCUMENT_TYPES = {"ct_report": "CT report", "laboratory_results": "Laboratory results"}

CT = Document("Jane Fictional CT.pdf", (Page(1, "CT CHEST REPORT"), Page(2, "Lung-RADS 4A")))
LABS = Document("labs.pdf", (Page(1, "LABORATORY REPORT"),))
CT_FACTS = make_facts(lung_rads={"quote": "Lung-RADS 4A", "page": 2, "value": "4A"})
LAB_FACTS = make_facts(
    document_type={"quote": "LABORATORY REPORT", "page": 1, "value": "laboratory_results"}
)


def _extract(documents, llm):
    return extract_facts(documents, DOCUMENT_TYPES, llm, SETTINGS)


def _invalid_json_error():
    try:
        DocumentFacts.model_validate_json('{"lung_rads": {"quote": "secret text"')
    except ValidationError as error:
        return error


def test_each_document_gets_its_own_call_and_facts():
    llm = FakeLLM({"CT CHEST": [CT_FACTS], "LABORATORY": [LAB_FACTS]})

    extracted = _extract([CT, LABS], llm)

    assert extracted == [
        ExtractedDocument(CT.name, CT_FACTS),
        ExtractedDocument(LABS.name, LAB_FACTS),
    ]
    assert len(llm.requests) == 2


def test_request_has_the_settings_page_numbers_and_document_types_but_no_file_name():
    llm = FakeLLM({"CT CHEST": [CT_FACTS]})

    _extract([CT], llm)

    [request] = llm.requests
    assert request["model"] == "test-model"
    assert request["output_config"] == {"effort": "high"}
    assert '<page number="2">\nLung-RADS 4A\n</page>' in request["messages"][0]["content"]
    assert "- ct_report: CT report\n- laboratory_results: Laboratory results" in request["system"]
    assert "Fictional" not in str(request)


def test_calls_run_in_parallel():
    both_started = Barrier(2, timeout=5)

    class WaitingLLM(FakeLLM):
        def parse(self, **request):
            both_started.wait()
            return super().parse(**request)

    llm = WaitingLLM({"CT CHEST": [CT_FACTS], "LABORATORY": [LAB_FACTS]})

    assert all(document.facts for document in _extract([CT, LABS], llm))


def _api_error(error_type, status, message="secret text"):
    request = httpx2.Request("POST", "https://api.example.com")
    response = httpx2.Response(status, request=request, headers={"request-id": "req_123"})
    return error_type(message, response=response, body=None)


NO_CREDIT = "Your credit balance is too low to access the Anthropic API."
FAILURES = [
    (_api_error(BadRequestError, 400, NO_CREDIT), "has no credit left"),
    (_api_error(BadRequestError, 400), "rejected the request (status 400)"),
    (_api_error(AuthenticationError, 401), "API key is missing or invalid"),
    (_api_error(NotFoundError, 404), "model wasn't found"),
    (_api_error(RateLimitError, 429), "limit was reached"),
    (_api_error(InternalServerError, 500), "unavailable or overloaded"),
    (APIConnectionError(request=httpx2.Request("POST", "https://x")), "couldn't be reached"),
    (_invalid_json_error(), "incomplete or invalid"),
    ("refusal", "refused to answer"),
    ("max_tokens", "was cut off"),
    ("schema_enforcement_failed", "didn't match the schema"),
]


@pytest.mark.parametrize("failure", [failure for failure, _ in FAILURES])
def test_failed_call_is_retried_once(failure):
    llm = FakeLLM({"CT CHEST": [failure, CT_FACTS]})

    assert _extract([CT], llm) == [ExtractedDocument(CT.name, CT_FACTS)]


@pytest.mark.parametrize(("failure", "reason"), FAILURES, ids=[reason for _, reason in FAILURES])
def test_second_failure_is_explained_and_other_documents_keep_their_facts(failure, reason):
    llm = FakeLLM({"CT CHEST": [failure, failure, CT_FACTS], "LABORATORY": [LAB_FACTS]})

    ct, labs = _extract([CT, LABS], llm)

    assert ct.facts is None
    assert ct.missing_reason.startswith("the AI extraction failed after 2 attempts: ")
    assert reason in ct.missing_reason
    assert "secret text" not in ct.missing_reason
    assert labs.facts == LAB_FACTS
    assert len(llm.requests) == 3


def test_unreadable_document_is_not_sent_and_keeps_its_reason():
    scan = Document("scan.pdf", unreadable_reason="the file has no text layer")
    llm = FakeLLM({})

    assert _extract([scan], llm) == [
        ExtractedDocument("scan.pdf", missing_reason="the file has no text layer")
    ]
    assert llm.requests == []


def test_logs_show_each_attempt_without_document_text(caplog):
    llm = FakeLLM({"CT CHEST": [_api_error(BadRequestError, 400), _invalid_json_error()]})

    with caplog.at_level(logging.DEBUG):
        _extract([CT], llm)

    assert "document 1 of 1: API status 400, request id req_123" in caplog.text
    assert "attempt 1 failed: the AI service rejected the request" in caplog.text
    assert "attempt 2 failed: the AI's answer was incomplete or invalid" in caplog.text
    assert "Extraction stopped: 0 document(s) with facts, 1 without" in caplog.text
    for content in ("secret text", "CT CHEST", "Fictional"):
        assert content not in caplog.text


REPORT = Document(
    "ct.pdf",
    (
        Page(1, "CT CHEST REPORT\nNodule in the right upper\nlobe with spiculated   margins."),
        Page(2, "Lung-RADS 4A. Tissue sampling recommended."),
    ),
)


def _cited(value, quote, page=1):
    return {"value": value, "quote": quote, "page": page}


def _verify(document=REPORT, **values):
    extracted = ExtractedDocument(document.name, make_facts(**values))
    [verified] = verify_facts([extracted], [document], DOCUMENT_TYPES)
    return verified


def test_verified_values_are_kept_unchanged():
    values = {
        "document_type": _cited("ct_report", "CT CHEST REPORT"),
        # The line break and the extra spaces of the page don't matter.
        "nodule_lobe": _cited("right upper lobe", "Nodule in the right upper lobe"),
        "nodule_characteristics": [_cited("spiculated margins", "spiculated margins")],
        "lung_rads": _cited("4A", "Lung-RADS 4A", page=2),
    }

    verified = _verify(**values)

    assert verified.facts == make_facts(**values)
    assert verified.dropped_fields == ()


@pytest.mark.parametrize(
    ("quote", "page"),
    [
        ("Lung-RADS 4B", 2),
        ("Lung-RADS 4A", 1),
        ("Lung-RADS 4A", 3),
        ("lung-rads 4a", 2),
        ("", 2),
        ("  ", 2),
    ],
    ids=["invented", "wrong page", "no such page", "changed letters", "empty", "blank"],
)
def test_value_with_an_unverified_quote_is_dropped(quote, page):
    verified = _verify(
        lung_rads=_cited("4A", quote, page),
        tissue_sampling_recommended=_cited(True, "Tissue sampling recommended", page=2),
    )

    assert verified.facts.lung_rads is None
    assert verified.facts.tissue_sampling_recommended.value is True
    assert verified.dropped_fields == ("lung_rads",)


def test_only_the_unverified_items_of_a_list_are_dropped():
    real = _cited("spiculated margins", "spiculated margins")

    verified = _verify(nodule_characteristics=[real, _cited("cavitation", "cavitation seen")])

    assert verified.facts == make_facts(nodule_characteristics=[real])
    assert verified.dropped_fields == ("nodule_characteristics",)


@pytest.mark.parametrize(
    ("document_type", "quote"),
    [("ct_report", "MRI REPORT"), ("mri_report", "CT CHEST REPORT")],
    ids=["invented title", "type not on the list"],
)
def test_unverified_or_unlisted_document_type_is_unknown(document_type, quote):
    verified = _verify(document_type=_cited(document_type, quote))

    assert verified.facts.document_type is None
    assert verified.dropped_fields == ("document_type",)


def test_document_without_facts_passes_through_verification():
    failed = ExtractedDocument(REPORT.name, missing_reason="the AI refused to answer")

    assert verify_facts([failed], [REPORT], DOCUMENT_TYPES) == [failed]


def test_verification_logs_field_names_but_no_quotes(caplog):
    with caplog.at_level(logging.DEBUG):
        _verify(lung_rads=_cited("4A", "secret text"))

    assert "document 1 of 1: dropped values of lung_rads" in caplog.text
    assert "secret text" not in caplog.text


def _lab(test, value, reference_range):
    return {"test": test, "value": value, "reference_range": reference_range}


@pytest.mark.parametrize(
    ("field", "quote", "right", "wrong"),
    [
        ("lung_rads", "Lung-RADS Category: 3", "3", "4A"),
        ("lung_rads", "Lung-RADS Category: 4B", "4B", "4"),
        ("nodule_dimensions_mm", "an 18 x 15 mm nodule", [18, 15], [18, 12]),
        ("nodule_dimensions_mm", "an 18x15mm nodule", [18, 15], [15, 51]),
        ("suv_max", "SUVmax 4.2", 4.2, 2.4),
        ("fev1_percent", "FEV1 62% predicted", 62, 1),
        ("dlco_percent", "DLCO 58% predicted", 58, 5),
        ("stated_age", "71-year-old female", 71, 17),
    ],
)
def test_number_or_code_must_appear_in_its_quote(field, quote, right, wrong):
    page = Document("report.pdf", (Page(1, quote),))

    assert getattr(_verify(page, **{field: _cited(right, quote)}).facts, field).value == right
    assert _verify(page, **{field: _cited(wrong, quote)}).dropped_fields == (field,)


@pytest.mark.parametrize(
    ("field", "quote", "right", "wrong"),
    [
        ("cpt_codes", "31629 - Bronchoscopy", "31629", "31632"),
        (
            "malignancy_risks",
            "Brock model: 68%",
            {"model": "Brock", "percent": 68},
            {"model": "Brock", "percent": 86},
        ),
        ("lab_results", "INR 1.0 0.9-1.1", _lab("INR", 1.0, "0.9 - 1.1"), _lab("PT", 1.0, "")),
        ("lab_results", "INR 1.9 0.9-1.1", _lab("INR", 1.9, "0.9-1.1"), _lab("INR", 1.0, "")),
        ("lab_results", "INR 1.9 0.9-1.1", _lab("INR", 1.9, ""), _lab("INR", 1.9, "0.9-2.1")),
    ],
)
def test_number_or_code_in_a_list_must_appear_in_its_quote(field, quote, right, wrong):
    page = Document("report.pdf", (Page(1, quote),))

    verified = _verify(page, **{field: [_cited(right, quote), _cited(wrong, quote)]})

    assert verified.facts == make_facts(**{field: [_cited(right, quote)]})
    assert verified.dropped_fields == (field,)


def test_text_and_yes_no_values_need_only_a_real_quote():
    values = {
        "nodule_lobe": _cited("right upper lobe", "CT CHEST REPORT"),
        "tissue_sampling_recommended": _cited(False, "Tissue sampling recommended", page=2),
    }

    assert _verify(**values).facts == make_facts(**values)
