import logging
import re
from datetime import date

import pytest

from priorauth.identity import Identity, read_identities, redact_documents
from priorauth.ingestion import Document, Page

REQUEST_FORM = """PRIOR AUTHORIZATION REQUEST
Tracking #: PA-2031-556677 Priority: Routine
Beneficiary Name: RIVERSTONE, JANE Q. Date of Birth: 04/09/1960
Medicare ID (MBI): 9ZZ9-ZZ9-ZZ99 Gender: Female
Address: 12 Imaginary Oak Lane City/State/ZIP: Faketown, CA 90000
Phone: (555) 010-0147 Alt Phone: 555-010-0198
Provider Name: Alex Sample, MD Specialty: Pulmonology
Requested DOS: May 20, 2031"""

CLINICAL_NOTES = """PULMONARY CONSULTATION NOTE
Patient: RIVERSTONE, JANE Q. DOB: 04/09/1960 MRN: 556677
Mrs. Riverstone is a 71-year-old female. Jane Riverstone's nodule is 12 mm, Lung-RADS 4A.
J. Riverstone (born April 9, 1960, also 4/9/60 and 1960-04-09) lives at 12 Imaginary Oak Lane.
Contact jriverstone@example.com or 555.010.0147. MBI 9ZZ9ZZ9ZZ99.
Document ID: DOC-2031-556677-001"""

LAB_REPORT = """LABORATORY REPORT
Patient: RIVERSTONE, JANE Q. Collection Date: 05/01/2031 08:15
DOB: 04/09/1960 Report Date: 05/01/2031
MRN: 556677 Accession #: LAB-2031-9556677
PT 12.0 seconds 11.0-13.5"""

PATIENT = Identity("Jane Q. Riverstone", date(1960, 4, 9), "556677")


def _document(*pages, name="document.pdf"):
    return Document(name, tuple(Page(number, text) for number, text in enumerate(pages, start=1)))


def _redacted_text(*texts):
    documents = [_document(text) for text in texts]
    redacted = redact_documents(documents, read_identities(documents))
    return "\n".join(page.text for document in redacted for page in document.pages)


def test_identity_is_read_and_normalized_from_each_document():
    form, notes, labs = read_identities(
        [_document(REQUEST_FORM), _document(CLINICAL_NOTES), _document(LAB_REPORT)]
    )

    # The form states no MRN and only the form states the case number.
    assert form == Identity("Jane Q. Riverstone", date(1960, 4, 9), None, "PA-2031-556677")
    assert notes == PATIENT
    assert labs == PATIENT


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("Patient: RIVERSTONE, JANE Q.", "Jane Q. Riverstone"),
        ("Patient Name: Jane Q. Riverstone", "Jane Q. Riverstone"),
        ("Name: Riverstone, Jane", "Jane Riverstone"),
        ("Patient: RIVERSTONE, JANE Accession #: CT-1", "Jane Riverstone"),
        ("Patient: O'FICTION-STONE, JANE | Female", "Jane O'Fiction-Stone"),
        ("Provider Name: Alex Sample", None),
        ("Patient: 71-year-old female", None),
        ("Patient: stable, comfortable", None),
    ],
)
def test_name_label_variants(header, expected):
    [identity] = read_identities([_document(header)])

    assert identity.name == expected


@pytest.mark.parametrize(
    "header",
    ["DOB: 4/9/1960", "Date of Birth: April 9, 1960", "DOB: 1960-04-09", "DOB: 04-09-1960"],
)
def test_date_of_birth_formats(header):
    [identity] = read_identities([_document(header)])

    assert identity.date_of_birth == date(1960, 4, 9)


@pytest.mark.parametrize(
    "header", ["MRN: 556677", "MRN 556677", "MRN#556677", "Medical Record Number: 556677"]
)
def test_mrn_label_variants(header):
    [identity] = read_identities([_document(header)])

    assert identity.mrn == "556677"


def test_redacted_text_contains_no_patient_identifiers():
    """The leak test required by DECISIONS §9."""
    text = _redacted_text(REQUEST_FORM, CLINICAL_NOTES, LAB_REPORT)

    for identifier in (
        *("riverstone", "jane", "556677", "9zz9", "imaginary", "faketown", "90000"),
        *("010-01", "010.01", "1960", "4/9/60", "example.com"),
    ):
        assert identifier not in text.lower()
    assert not re.search(r"\b[JQ]\.", text)


def test_redaction_keeps_the_clinical_text():
    text = _redacted_text(REQUEST_FORM, CLINICAL_NOTES, LAB_REPORT)

    assert "[PATIENT] is a 71-year-old female. [PATIENT]'s nodule is 12 mm, Lung-RADS 4A." in text
    assert "Provider Name: Alex Sample, MD" in text
    assert "Requested DOS: May 20, 2031" in text
    assert "Tracking #: [CASE_NUMBER]" in text
    assert "PT 12.0 seconds 11.0-13.5" in text


def test_identifier_found_in_one_document_is_removed_from_all():
    form = REQUEST_FORM + "\nChart 556677"

    assert "Chart [MRN]" in _redacted_text(form, CLINICAL_NOTES)


def test_ordinary_words_matching_a_short_name_or_suffix_are_kept():
    text = _redacted_text(
        "Patient: NO, ADAM III DOB: 04/09/1960\nNo effusion. Stage III disease. Mr. No agrees."
    )

    assert "No effusion. Stage III disease. [PATIENT] agrees." in text


@pytest.mark.parametrize(
    "text",
    [
        "Subject = Jane Riverstone, born 04/09/1960",
        "Patient: RIVERSTONE, JANE Q. Birthday 04/09/1960",
        "Patient: RIVERSTONE, JANE DOB: 04/09/1960\nPatient: OTHER, PERSON DOB: 01/01/1950",
    ],
    ids=["unknown header format", "no date of birth", "two patients in one document"],
)
def test_document_without_a_reliable_identity_is_withheld(text):
    documents = [_document(text, name="bad.pdf"), _document(CLINICAL_NOTES)]

    identities = read_identities(documents)
    withheld, sent = redact_documents(documents, identities)

    assert identities[0].name is None or identities[0].date_of_birth is None
    assert withheld.name == "bad.pdf"
    assert withheld.pages == ()
    assert "withheld" in withheld.unreadable_reason
    assert sent.pages


def test_unreadable_document_stays_unreadable_with_its_reason():
    document = Document("scan.pdf", unreadable_reason="the file has no text layer")

    identities = read_identities([document])

    assert identities == [Identity()]
    assert redact_documents([document], identities) == [document]


def test_logs_contain_no_identifiers(caplog):
    with caplog.at_level(logging.DEBUG):
        _redacted_text(REQUEST_FORM, CLINICAL_NOTES)

    assert "not found: mrn" in caplog.text
    assert not re.search("riverstone|jane|556677|1960", caplog.text, re.IGNORECASE)


def test_two_patients_in_one_document_are_reported_as_conflicting():
    text = "Patient: RIVERSTONE, JANE DOB: 04/09/1960\nPatient: OTHER, PERSON DOB: 01/01/1950"

    assert read_identities([_document(text)]) == [Identity(is_conflicting=True)]
