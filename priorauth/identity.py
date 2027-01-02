"""Reads patient identity from document headers and redacts it before the LLM (DECISIONS §9)."""

import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields, replace
from datetime import date, datetime

from priorauth.ingestion import Document, Page

logger = logging.getLogger(__name__)

# "Name:" counts only at the start of a line: "Provider Name:" isn't the patient.
NAME_LABEL = re.compile(
    r"(?:\b(?:Patient|Beneficiary)(?:[ \t]+Name)?|^[ \t]*Name)[ \t]*:[ \t]*(.+)",
    re.IGNORECASE | re.MULTILINE,
)
DOB_LABEL = re.compile(
    r"\b(?:DOB|Date of Birth)[ \t]*:[ \t]*"
    r"(\d{1,4}[/-]\d{1,2}[/-]\d{1,4}|[A-Z]+[ \t]+\d{1,2},?[ \t]+\d{4})",
    re.IGNORECASE,
)
MRN_LABEL = re.compile(
    r"\b(?:MRN[ \t:#]*|Medical Record(?:[ \t]+(?:Number|No\.?))?[ \t]*[:#][ \t#:]*)"
    r"([\w-]*\d[\w-]*)",
    re.IGNORECASE,
)
CASE_NUMBER_LABEL = re.compile(
    r"\b(?:Tracking|Case)[ \t]*(?:#|Number|No\.?|ID)[ \t]*:?[ \t]*([\w-]*\d[\w-]*)", re.IGNORECASE
)

# Headers put several labels on one line, so a name ends where the next label starts.
NEXT_LABEL = re.compile(
    r"[ \t]+(?:DOB|DOS|MRN|Date|Medical|Accession|Collection|Exam|Test|Report|Visit|Gender|Sex|Age"
    r"|Tracking|Case)\b[^:#\n]{0,20}[:#].*|[ \t]*[|(].*",
    re.IGNORECASE,
)
NAME_WORD = r"[^\W\d_a-z](?:[^\W\d_]|['-])*\.?"
FULL_NAME = re.compile(rf"{NAME_WORD}(?:,?[ \t]+{NAME_WORD}){{1,4}}")
NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}

DOB_FORMATS = ("%m/%d/%Y", "%m-%d-%Y", "%Y-%m-%d", "%B %d %Y", "%b %d %Y")

# Patient contact details can't be told apart from a clinic's, so all of them are deleted.
# No clinical field needs them.
DELETED = (
    re.compile(
        r"\b(?:Medicare[ \t]+(?:ID|Number|No\.?)|MBI)\b[^:\n]{0,10}:[ \t]*\S+", re.IGNORECASE
    ),
    # The format of a Medicare Beneficiary Identifier, wherever it appears.
    re.compile(r"\b[1-9][A-Z][A-Z0-9]\d-?[A-Z][A-Z0-9]\d-?[A-Z]{2}\d{2}\b", re.IGNORECASE),
    re.compile(r"\S+@\S+"),
    re.compile(r"(?<!\d)(?:\+?1[-. ]?)?(?:\(\d{3}\)[ ]?|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)"),
    re.compile(r"\baddress[ \t]*:.*", re.IGNORECASE),
    re.compile(
        r"\b\d{1,6}[ ](?:[A-Z][\w'.]*[ ]){1,4}"
        r"(?:Street|St|Avenue|Ave|Boulevard|Blvd|Drive|Road|Rd|Lane|Ln|Court|Way|Place)\b"
    ),
    re.compile(r"\b[A-Z][A-Za-z.' ]*,[ ][A-Z]{2}[ ]\d{5}(?:-\d{4})?\b"),
)


@dataclass(frozen=True)
class Identity:
    """Patient identity as stated in one document. None means not stated or not readable."""

    name: str | None = None
    date_of_birth: date | None = None
    mrn: str | None = None
    case_number: str | None = None


def read_identities(documents: Sequence[Document]) -> list[Identity]:
    """Read each document's identity from its labeled headers, in order."""
    logger.info("Identity started: %d document(s)", len(documents))
    identities = []
    for position, document in enumerate(documents, start=1):
        identity = _read_identity(document)
        identities.append(identity)
        missing = [
            field.name for field in fields(identity) if getattr(identity, field.name) is None
        ]
        logger.info(
            "Identity of document %d of %d read; not found: %s",
            position,
            len(documents),
            ", ".join(missing) or "nothing",
        )
    logger.info("Identity stopped: all documents processed")
    return identities


def redact_documents(
    documents: Sequence[Document], identities: Sequence[Identity]
) -> list[Document]:
    """Return the documents without patient identifiers, safe to send to the LLM.

    Identifiers found in any document are removed from all of them. A document whose own name
    or date of birth wasn't read can't be redacted reliably, so its text is withheld.
    """
    logger.info("Redaction started: %d document(s)", len(documents))
    replacements = [item for identity in set(identities) for item in _replacements(identity)]
    # Longer identifiers that contain others, such as the case number, are replaced first.
    replacements.sort(key=lambda item: item[0])
    redacted = []
    for document, identity in zip(documents, identities, strict=True):
        if document.unreadable_reason is None and (
            identity.name is None or identity.date_of_birth is None
        ):
            document = Document(
                document.name,
                unreadable_reason="the patient's name or date of birth can't be read from its "
                "headers, so its text was withheld from the AI",
            )
        pages = tuple(
            replace(page, text=_redact(page.text, replacements)) for page in document.pages
        )
        redacted.append(replace(document, pages=pages))
    withheld = sum(
        after.unreadable_reason != before.unreadable_reason
        for before, after in zip(documents, redacted, strict=True)
    )
    logger.info("Redaction stopped: %d document(s) withheld", withheld)
    return redacted


def _read_identity(document: Document) -> Identity:
    text = _join(document.pages)
    readings: dict[str, set] = {
        "name": {_parse_name(value) for value in NAME_LABEL.findall(text)},
        "date_of_birth": {_parse_date(value) for value in DOB_LABEL.findall(text)},
        "mrn": set(MRN_LABEL.findall(text)),
        "case_number": set(CASE_NUMBER_LABEL.findall(text)),
    }
    found = {field: values - {None} for field, values in readings.items()}
    if any(len(values) > 1 for values in found.values()):
        # E.g. a page of another patient filed in this document: none of it can be trusted.
        logger.warning("A document states conflicting identities")
        return Identity()
    return Identity(**{field: next(iter(values), None) for field, values in found.items()})


def _join(pages: Iterable[Page]) -> str:
    return "\n".join(page.text for page in pages)


def _parse_name(header_value: str) -> str | None:
    """Turn "DOE, JANE Q." or "Jane Q. Doe" into "Jane Q. Doe"."""
    name = NEXT_LABEL.sub("", header_value).strip().replace("’", "'")
    if not FULL_NAME.fullmatch(name):
        return None
    if "," in name:
        last, first = name.split(",", maxsplit=1)
        name = f"{first.strip()} {last}"
    name = " ".join(name.replace(",", " ").split())
    return name.title() if name.isupper() else name


def _parse_date(header_value: str) -> date | None:
    value = " ".join(header_value.replace(",", " ").split())
    for date_format in DOB_FORMATS:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue
    return None


def _redact(text: str, replacements: Iterable[tuple[int, re.Pattern[str], str]]) -> str:
    for pattern in DELETED:
        text = pattern.sub("", text)
    for _, pattern, placeholder in replacements:
        text = pattern.sub(placeholder, text)
    return text


def _replacements(identity: Identity) -> list[tuple[int, re.Pattern[str], str]]:
    """Patterns for one identity, each with its order and placeholder."""
    found = []
    if identity.case_number:
        pattern = re.compile(re.escape(identity.case_number), re.IGNORECASE)
        found.append((1, pattern, "[CASE_NUMBER]"))
    if identity.mrn:
        # Report and accession numbers can embed the MRN, so the whole token goes.
        pattern = re.compile(rf"[\w-]*{re.escape(identity.mrn)}[\w-]*", re.IGNORECASE)
        found.append((2, pattern, "[MRN]"))
    if identity.date_of_birth:
        found.append((3, _date_pattern(identity.date_of_birth), "[DOB]"))
    if identity.name:
        found.append((4, _name_pattern(identity.name), "[PATIENT]"))
    return found


def _date_pattern(value: date) -> re.Pattern[str]:
    """Match a date in any common written form."""
    year = rf"(?:{value.year}|{value:%y})"
    month, day = f"0?{value.month}", f"0?{value.day}"
    full_month = f"{value:%B}"
    month_name = rf"{full_month[:3]}(?:{full_month[3:]})?\.?"
    separator = r"[ ]?[/.-][ ]?"
    forms = (
        separator.join((month, day, year)),
        separator.join((day, month, year)),
        separator.join((str(value.year), month, day)),
        rf"{month_name}\s+{day}(?:st|nd|rd|th)?,?\s+{year}",
        rf"{day}(?:st|nd|rd|th)?[\s-]+{month_name},?[\s-]+{year}",
    )
    return re.compile(rf"(?<!\d)(?:{'|'.join(forms)})(?!\d)", re.IGNORECASE)


def _name_pattern(name: str) -> re.Pattern[str]:
    """Match the name in full, in any order, with a title, or any single part of it."""
    parts = [part.strip(".") for part in re.split(r"[ -]", name)]
    parts = [part for part in parts if part and part.lower() not in NAME_SUFFIXES]
    words = [part for part in parts if len(part) > 1]
    initials = {part[0].upper() for part in parts}

    def any_of(options: Iterable[str]) -> str:
        ordered = sorted(set(options), key=len, reverse=True)
        escaped = "|".join(re.escape(option).replace("'", "['’]") for option in ordered)
        return rf"(?<![^\W\d_])(?i:{escaped})(?![^\W\d_])"

    word = any_of(words)
    # Two-letter names such as "No" or "An" are also ordinary words. Alone, they are left in
    # place: removing a "No" could reverse a clinical finding.
    standalone = [part for part in words if len(part) > 2]
    starts = [
        rf"\b(?i:Mrs|Mr|Ms|Miss|Mx|Dr)\b\.?\s*{word}",
        rf"{word}[ ,-]+{word}",
        *([any_of(standalone)] if standalone else []),
    ]
    initial = rf"\b[{''.join(sorted(initials))}]\b\.?"
    return re.compile(
        rf"(?:\b{parts[0][0].upper()}\.[ ]?(?:{initial}[ ]?)?)?"
        rf"(?:{'|'.join(starts)})(?:[ ,-]+(?:{word}|{initial}))*"
    )
