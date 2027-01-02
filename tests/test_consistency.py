import logging
from dataclasses import replace
from datetime import date

import pytest
from fake_llm import make_facts

from priorauth.clinical_rules import load_clinical_rules
from priorauth.consistency import check_consistency
from priorauth.extraction import ExtractedDocument
from priorauth.identity import Identity

PATIENT = Identity("Jane Q. Riverstone", date(1960, 4, 9), "556677")
GAPS_OF_SAMPLE_SHAPED_CASE = [
    "AGE_MISMATCH",
    "ADDITIONAL_LOBE_UNEXPLAINED",
    "PET_CT_REPORT_MISSING",
]


def _cited(value):
    return {"value": value, "quote": "quote", "page": 1}


def _check(*documents, identities=None):
    """Check documents given as dicts of plain values; lists become lists of cited values."""
    extracted = []
    for number, values in enumerate(documents, start=1):
        cited = {
            field: [_cited(item) for item in value]
            if field in ("cpt_codes", "pet_ct_findings")
            else _cited(value)
            for field, value in values.items()
        }
        extracted.append(ExtractedDocument(f"doc{number}.pdf", make_facts(**cited)))
    return check_consistency(
        extracted, identities or [PATIENT] * len(extracted), load_clinical_rules()
    )


def _codes(discrepancies):
    return [discrepancy.code for discrepancy in discrepancies]


def test_case_shaped_like_the_sample_has_exactly_the_three_expected_gaps():
    nodule = {"nodule_lobe": "right upper lobe", "lung_rads": "4B", "stated_age": 70}
    form = nodule | {
        "document_type": "prior_authorization_request",
        "requested_date": "2031-05-20",
        "cpt_codes": ["31629", "31632", "77012"],
        "nodule_dimensions_mm": [14],
        "pet_ct_findings": ["FDG-avid nodule"],
        "suv_max": 3.1,
    }
    ct = nodule | {"document_type": "ct_report", "nodule_dimensions_mm": [14, 11]}
    lung_function = {"document_type": "pulmonary_function_test", "stated_age": 71}

    discrepancies = _check(
        form, ct, lung_function, identities=[replace(PATIENT, mrn=None), PATIENT, PATIENT]
    )

    assert _codes(discrepancies) == GAPS_OF_SAMPLE_SHAPED_CASE
    assert not any(discrepancy.is_material for discrepancy in discrepancies)


@pytest.mark.parametrize(
    ("other", "code"),
    [
        (replace(PATIENT, name="John Q. Riverstone"), "NAME_MISMATCH"),
        (replace(PATIENT, date_of_birth=date(1961, 4, 9)), "DATE_OF_BIRTH_MISMATCH"),
        (replace(PATIENT, mrn="998877"), "MRN_MISMATCH"),
        (Identity(is_conflicting=True), "CONFLICTING_IDENTITY"),
    ],
)
def test_different_identity_is_material_and_described_without_identifiers(other, code):
    [discrepancy] = _check({}, {}, identities=[PATIENT, other])

    assert discrepancy.code == code
    assert discrepancy.is_material
    assert "doc2.pdf" in discrepancy.description
    for identifier in ("Riverstone", "1960", "1961", "556677", "998877"):
        assert identifier not in discrepancy.description


@pytest.mark.parametrize(
    "other",
    [Identity(), replace(PATIENT, mrn=None), replace(PATIENT, name="JANE Q. RIVERSTONE")],
    ids=["nothing stated", "no MRN", "other capitalization"],
)
def test_identity_that_is_not_stated_or_only_formatted_differently_is_no_mismatch(other):
    assert _check({}, {}, identities=[PATIENT, other]) == []


@pytest.mark.parametrize(
    ("field", "first", "second", "code"),
    [
        ("nodule_lobe", "right upper lobe", "left upper lobe", "NODULE_LOBE_MISMATCH"),
        ("nodule_dimensions_mm", [18, 15], [12], "NODULE_SIZE_MISMATCH"),
        ("lung_rads", "4B", "3", "LUNG_RADS_MISMATCH"),
    ],
)
def test_different_nodule_facts_are_material(field, first, second, code):
    [discrepancy] = _check({field: first}, {field: second})

    assert discrepancy.code == code
    assert discrepancy.is_material
    assert "(doc1.pdf)" in discrepancy.description
    assert "(doc2.pdf)" in discrepancy.description


@pytest.mark.parametrize(
    ("field", "first", "second"),
    [
        ("nodule_lobe", "right upper lobe", "right upper lobe"),
        ("nodule_dimensions_mm", [18, 15], [18]),
        ("nodule_dimensions_mm", [18, 15], []),
        ("lung_rads", "4B", "4b"),
    ],
)
def test_matching_nodule_facts_are_consistent(field, first, second):
    assert _check({field: first}, {field: second}, {}) == []


@pytest.mark.parametrize(
    ("requested_date", "stated_age", "expected"),
    [
        ("2031-05-20", 71, []),
        ("2031-05-20", 70, [("AGE_MISMATCH", False)]),
        ("2031-05-20", 72, [("AGE_MISMATCH", False)]),
        ("2031-05-20", 17, [("AGE_CONFLICT", True)]),
        ("2031-04-09", 71, []),
        ("2031-04-08", 70, []),
    ],
    ids=["same", "one less", "one more", "far off", "on the birthday", "day before birthday"],
)
def test_stated_age_is_compared_with_the_age_on_the_requested_date(
    requested_date, stated_age, expected
):
    discrepancies = _check({"requested_date": requested_date}, {"stated_age": stated_age})

    assert [(item.code, item.is_material) for item in discrepancies] == expected


def test_age_check_is_skipped_without_a_requested_date_or_a_date_of_birth():
    assert _check({"stated_age": 17}) == []
    assert _check({"stated_age": 17, "requested_date": "2031-05-20"}, identities=[Identity()]) == []


@pytest.mark.parametrize(
    "document",
    [
        {"cpt_codes": ["31629"], "nodule_lobe": "right upper lobe"},
        {"cpt_codes": ["31632"]},
        {"nodule_lobe": "right upper lobe"},
    ],
    ids=["code not requested", "lobe unknown", "no codes"],
)
def test_additional_lobe_rule_stays_silent(document):
    assert _check(document) == []


@pytest.mark.parametrize("quoted", [{"pet_ct_findings": ["FDG-avid"]}, {"suv_max": 3.1}])
def test_quoted_pet_ct_result_needs_the_report(quoted):
    [gap] = _check(quoted)

    assert gap.code == "PET_CT_REPORT_MISSING"
    assert not gap.is_material
    assert _check(quoted, {"document_type": "pet_ct_report"}) == []


def test_document_without_facts_is_a_gap_naming_it_and_the_reason():
    scan = ExtractedDocument("scan.pdf", missing_reason="the file has no text layer")

    [gap] = check_consistency([scan], [Identity()], load_clinical_rules())

    assert gap.code == "DOCUMENT_NOT_REVIEWED"
    assert not gap.is_material
    assert "scan.pdf" in gap.description
    assert "the file has no text layer" in gap.description


def test_logs_contain_codes_only(caplog):
    with caplog.at_level(logging.DEBUG):
        _check({"lung_rads": "4B"}, {"lung_rads": "3"})

    assert "Consistency stopped: found LUNG_RADS_MISMATCH" in caplog.text
    assert "doc1.pdf" not in caplog.text
