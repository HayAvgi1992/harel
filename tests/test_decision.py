import logging
from dataclasses import replace
from datetime import date

import pytest
from fake_llm import make_facts

from priorauth.clinical_rules import load_clinical_rules
from priorauth.consistency import Discrepancy
from priorauth.decision import decide
from priorauth.extraction import ExtractedDocument
from priorauth.identity import Identity
from priorauth.schemas import Status

PATIENT = Identity("Jane Q. Riverstone", date(1960, 4, 9), "556677")


def _cited(value, quote="quote"):
    return {"value": value, "quote": quote, "page": 1}


def _lab(test, value, reference_range):
    return _cited({"test": test, "value": value, "reference_range": reference_range})


PT = _lab("PT", 12.0, "11.0-13.5")
INR = _lab("INR", 1.0, "0.9-1.1")
PTT = _lab("PTT", 30.0, "25.0-35.0")


def _case(**changes):
    """An approvable case without a PET-CT report. `changes` override facts by document."""
    documents = {
        "form": {
            "document_type": _cited("prior_authorization_request"),
            "procedure": _cited("Robotic bronchoscopy with biopsy"),
            "cpt_codes": [_cited("31629"), _cited("77012")],
        },
        "notes": {
            "document_type": _cited("clinical_notes"),
            "procedure_rationale": _cited(
                "reached through the airways", "Peripheral lesion reached through the airways"
            ),
        },
        "ct": {
            "document_type": _cited("ct_report"),
            "nodule_lobe": _cited("left upper lobe"),
            "lung_rads": _cited("4A", "Lung-RADS Category: 4A"),
            "tissue_sampling_recommended": _cited(True),
        },
        "labs": {
            "document_type": _cited("laboratory_results"),
            "lab_results": [PT, INR, PTT],
        },
        "pft": {
            "document_type": _cited("pulmonary_function_test"),
            "fev1_percent": _cited(71),
            "can_tolerate_procedure": _cited(True),
        },
    }
    return [
        ExtractedDocument(f"{name}.pdf", make_facts(**(facts | changes.get(name, {}))))
        for name, facts in documents.items()
    ]


def _decide(extracted, identities=None, discrepancies=()):
    identities = identities or [PATIENT] * len(extracted)
    return decide(extracted, identities, discrepancies, load_clinical_rules())


def _failed_checks(decision):
    return [check.id for check in decision.checks if not check.passed]


def _reasons(decision):
    return tuple(failure.description for failure in decision.failures)


def test_complete_case_is_approved_without_a_pet_ct_report():
    decision = _decide(_case())

    assert decision.status == Status.APPROVE
    assert _reasons(decision) == ()
    assert [check.id for check in decision.checks] == ["C1", "C2", "C3", "C4"]
    assert _failed_checks(decision) == []
    assert decision.coagulation_status == "Normal"


def test_checks_cite_the_document_page_and_quote():
    nodule_check = _decide(_case()).checks[0]

    citation = nodule_check.citations[0]
    assert (citation.document, citation.page, citation.quote) == (
        "ct.pdf",
        1,
        "Lung-RADS Category: 4A",
    )


@pytest.mark.parametrize(
    ("changes", "check", "reason"),
    [
        ({"ct": {"lung_rads": _cited("3")}}, "C1", "Lung-RADS 3 (ct.pdf) isn't in the suspicious"),
        ({"ct": {"lung_rads": None}}, "C1", "the Lung-RADS category is missing"),
        ({"ct": {"nodule_lobe": None}}, "C1", "the nodule's location or size is missing"),
        (
            {"ct": {"tissue_sampling_recommended": None}},
            "C2",
            "the recommendation for tissue sampling is missing",
        ),
        (
            {"notes": {"tissue_sampling_recommended": _cited(False)}},
            "C2",
            "notes.pdf doesn't recommend tissue sampling",
        ),
        ({"form": {"procedure": None}}, "C3", "the requested procedure is missing"),
        ({"form": {"cpt_codes": []}}, "C3", "the requested CPT code is missing"),
        ({"form": {"cpt_codes": [_cited("77012")]}}, "C3", "code 31629 isn't requested"),
        (
            {"form": {"cpt_codes": [_cited("31629"), _cited("99999")]}},
            "C3",
            "CPT code 99999 isn't expected with a lung biopsy",
        ),
        (
            {"notes": {"procedure_rationale": None}},
            "C3",
            "the reason for choosing the procedure is missing",
        ),
        (
            {"notes": {"procedure_rationale": _cited("lower risk", "Lower pneumothorax risk")}},
            "C3",
            "doesn't refer to the lesion's location",
        ),
        ({"labs": {"lab_results": [PT, PTT]}}, "C4", "the INR result is missing"),
        (
            {"labs": {"lab_results": [PT, PTT, _lab("INR", 1.6, "0.9-1.1")]}},
            "C4",
            "INR 1.6 (labs.pdf) is outside the lab's range 0.9-1.1",
        ),
        (
            {"labs": {"lab_results": [PT, PTT, _lab("INR", 1.0, "")]}},
            "C4",
            "INR (labs.pdf) has no readable reference range",
        ),
        (
            {"pft": {"can_tolerate_procedure": None}},
            "C4",
            "the conclusion that the patient can tolerate the procedure is missing",
        ),
        (
            {"pft": {"can_tolerate_procedure": _cited(False)}},
            "C4",
            "pft.pdf concludes that the patient can't tolerate the procedure",
        ),
        ({"pft": {"fev1_percent": None}}, "C4", "the FEV1 result is missing"),
    ],
)
def test_each_failed_criterion_goes_to_manual_review_with_its_reason(changes, check, reason):
    decision = _decide(_case(**changes))

    assert decision.status == Status.MANUAL_REVIEW
    assert _failed_checks(decision) == [check]
    [failure] = _reasons(decision)
    assert reason in failure


@pytest.mark.parametrize(
    ("position", "reason"),
    [
        (3, "the coagulation test is missing: the case has no Laboratory results"),
        (4, "the lung function test is missing: the case has no Pulmonary function test report"),
    ],
)
def test_missing_test_document_goes_to_manual_review(position, reason):
    case = _case()
    del case[position]

    decision = _decide(case)

    assert decision.status == Status.MANUAL_REVIEW
    assert _reasons(decision) == (reason,)


def test_codes_mentioned_only_outside_the_request_form_are_not_requested():
    decision = _decide(
        _case(form={"cpt_codes": [_cited("77012")]}, notes={"cpt_codes": [_cited("31629")]})
    )

    assert _failed_checks(decision) == ["C3"]


def test_unverified_cpt_code_on_the_form_blocks_approval():
    case = _case()
    case[0] = replace(case[0], dropped_fields=("cpt_codes",))

    decision = _decide(case)

    assert _failed_checks(decision) == ["C3"]
    assert _reasons(decision) == ("a CPT code requested in form.pdf couldn't be verified",)


def test_missing_fact_names_the_unreadable_document_and_the_unverified_value():
    case = _case(ct={"lung_rads": None})
    case[2] = replace(case[2], dropped_fields=("lung_rads",))
    case.append(ExtractedDocument("scan.pdf", missing_reason="the file has no text layer"))

    [failure] = _reasons(_decide(case))

    assert "an unverified value was dropped in ct.pdf" in failure
    assert "not reviewed: scan.pdf" in failure


def test_unreadable_document_without_a_required_fact_does_not_block_approval():
    case = _case()
    case.append(ExtractedDocument("scan.pdf", missing_reason="the file has no text layer"))

    assert _decide(case).status == Status.APPROVE


@pytest.mark.parametrize(
    ("field", "label"),
    [("name", "name"), ("date_of_birth", "date of birth"), ("mrn", "MRN")],
)
def test_identity_must_be_stated_by_at_least_one_document(field, label):
    unstated = replace(PATIENT, **{field: None})

    decision = _decide(_case(), identities=[unstated] * 5)

    assert _reasons(decision) == (f"the patient's {label} is missing",)
    assert _decide(_case(), identities=[unstated] * 4 + [PATIENT]).status == Status.APPROVE


def test_document_of_unknown_type_goes_to_manual_review():
    decision = _decide(_case(notes={"document_type": None}))

    assert decision.status == Status.MANUAL_REVIEW
    assert _reasons(decision) == ("the type of notes.pdf couldn't be identified",)


def test_only_a_material_discrepancy_blocks_approval():
    gap = Discrepancy("AGE_MISMATCH", "one year off", is_material=False)
    material = Discrepancy("NODULE_LOBE_MISMATCH", "the lobe differs", is_material=True)

    assert _decide(_case(), discrepancies=[gap]).status == Status.APPROVE
    decision = _decide(_case(), discrepancies=[gap, material])
    assert decision.status == Status.MANUAL_REVIEW
    assert _reasons(decision) == ("the lobe differs",)


def test_empty_case_is_never_approved():
    decision = _decide([], identities=[])

    assert decision.status == Status.MANUAL_REVIEW
    assert _failed_checks(decision) == ["C1", "C2", "C3", "C4"]


@pytest.mark.parametrize(
    ("value", "printed", "status"),
    [
        (0.9, "0.9-1.1", "Normal"),
        (1.1, "0.9 – 1.1", "Normal"),
        (1.0, "0.9 to 1.1 ratio", "Normal"),
        (1.0, "<1.2", "Normal"),
        (1.2, "<1.2", "Abnormal"),
        (1.2, "<= 1.2", "Normal"),
        (0.8, "0.9-1.1", "Abnormal"),
        (1.0, ">1,200", None),
        (1.0, "1.1-0.9", None),
        (1.0, "see note", None),
    ],
)
def test_coagulation_is_judged_by_the_printed_range(value, printed, status):
    decision = _decide(_case(labs={"lab_results": [PT, PTT, _lab("INR", value, printed)]}))

    assert decision.coagulation_status == status
    assert (decision.status == Status.APPROVE) == (status == "Normal")


def test_coagulation_status_is_unknown_when_a_result_is_missing():
    assert _decide(_case(labs={"lab_results": [PT, INR]})).coagulation_status is None


def test_logs_contain_no_clinical_values_or_document_names(caplog):
    with caplog.at_level(logging.DEBUG):
        _decide(_case(ct={"lung_rads": _cited("3")}))

    assert "Decision stopped: MANUAL_REVIEW; failed checks: C1" in caplog.text
    assert "Lung-RADS" not in caplog.text
    assert "ct.pdf" not in caplog.text
