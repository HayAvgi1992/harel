"""Compares the same facts across the case's documents (DECISIONS §6)."""

import logging
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from priorauth import config
from priorauth.clinical_rules import ClinicalRules
from priorauth.extraction import ExtractedDocument
from priorauth.identity import Identity
from priorauth.schemas import DocumentFacts

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Discrepancy:
    """Something that doesn't add up. A material one sends the case to manual review."""

    code: str
    description: str
    is_material: bool


def check_consistency(
    extracted: Sequence[ExtractedDocument], identities: Sequence[Identity], rules: ClinicalRules
) -> list[Discrepancy]:
    """Find every discrepancy. `identities` are in the same order as the documents."""
    logger.info("Consistency started: %d document(s)", len(extracted))
    discrepancies = [
        *_check_identity(extracted, identities),
        *_check_nodule(extracted),
        *_check_age(extracted, identities),
        *_check_additional_lobe(extracted, rules),
        *_check_pet_ct_report(extracted),
        *_check_missing_documents(extracted),
    ]
    logger.info(
        "Consistency stopped: found %s",
        ", ".join(discrepancy.code for discrepancy in discrepancies) or "no discrepancies",
    )
    return discrepancies


def _discrepancy(code: str, **details: object) -> Discrepancy:
    return Discrepancy(
        code=code,
        description=config.Consistency.DESCRIPTIONS[code].format(**details),
        is_material=code in config.Consistency.MATERIAL_CODES,
    )


def _check_identity(
    extracted: Sequence[ExtractedDocument], identities: Sequence[Identity]
) -> Iterator[Discrepancy]:
    for document, identity in zip(extracted, identities, strict=True):
        if identity.is_conflicting:
            yield _discrepancy("CONFLICTING_IDENTITY", document=document.name)

    # The values themselves are never described: they identify the patient.
    for code, field in config.Consistency.IDENTITY_FIELDS.items():
        stated = {
            document.name: str(getattr(identity, field)).casefold()
            for document, identity in zip(extracted, identities, strict=True)
            if getattr(identity, field) is not None
        }
        if len(set(stated.values())) > 1:
            yield _discrepancy(code, documents=", ".join(stated))


def _check_nodule(extracted: Sequence[ExtractedDocument]) -> Iterator[Discrepancy]:
    readings: dict[str, Callable[[DocumentFacts], Any]] = {
        "NODULE_LOBE_MISMATCH": lambda facts: facts.nodule_lobe and facts.nodule_lobe.value,
        "NODULE_SIZE_MISMATCH": _largest_dimension,
        "LUNG_RADS_MISMATCH": lambda facts: facts.lung_rads and facts.lung_rads.value.upper(),
    }
    for code, read in readings.items():
        stated = _stated_values(extracted, read)
        if len({value for _, value in stated}) > 1:
            yield _discrepancy(code, values=_describe(stated))


def _largest_dimension(facts: DocumentFacts) -> float | None:
    """Some documents give only the largest dimension, so it's the one that's compared."""
    if facts.nodule_dimensions_mm is None:
        return None
    return max(facts.nodule_dimensions_mm.value, default=None)


def _check_age(
    extracted: Sequence[ExtractedDocument], identities: Sequence[Identity]
) -> Iterator[Discrepancy]:
    birth_dates = {identity.date_of_birth for identity in identities} - {None}
    service_dates = {
        value
        for _, value in _stated_values(
            extracted, lambda facts: facts.requested_date and facts.requested_date.value
        )
    }
    # Without one agreed date on each side there's no age to compare with.
    if len(birth_dates) != 1 or len(service_dates) != 1:
        return
    computed = _age_on(service_dates.pop(), birth_dates.pop())

    stated = _stated_values(extracted, lambda facts: facts.stated_age and facts.stated_age.value)
    # A document can be written before the birthday that precedes the service date.
    off_by_one = [(name, age) for name, age in stated if abs(age - computed) == 1]
    off_by_more = [(name, age) for name, age in stated if abs(age - computed) > 1]
    if off_by_one:
        yield _discrepancy("AGE_MISMATCH", values=_describe(off_by_one), computed=computed)
    if off_by_more:
        yield _discrepancy("AGE_CONFLICT", values=_describe(off_by_more), computed=computed)


def _age_on(day: date, birth_date: date) -> int:
    had_birthday = (day.month, day.day) >= (birth_date.month, birth_date.day)
    return day.year - birth_date.year - (not had_birthday)


def _check_additional_lobe(
    extracted: Sequence[ExtractedDocument], rules: ClinicalRules
) -> Iterator[Discrepancy]:
    code = rules.procedure.additional_lobe_cpt_code
    is_requested = any(
        cited.value == code
        for document in extracted
        if document.facts is not None
        for cited in document.facts.cpt_codes
    )
    lobes = {
        lobe
        for _, lobe in _stated_values(
            extracted, lambda facts: facts.nodule_lobe and facts.nodule_lobe.value
        )
    }
    if is_requested and len(lobes) == 1:
        yield _discrepancy("ADDITIONAL_LOBE_UNEXPLAINED", cpt_code=code, lobe=lobes.pop())


def _check_pet_ct_report(extracted: Sequence[ExtractedDocument]) -> Iterator[Discrepancy]:
    has_report = any(
        document_type == config.Consistency.PET_CT_DOCUMENT_TYPE
        for _, document_type in _stated_values(
            extracted, lambda facts: facts.document_type and facts.document_type.value
        )
    )
    quoted_in = [
        document.name
        for document in extracted
        if document.facts is not None and (document.facts.pet_ct_findings or document.facts.suv_max)
    ]
    if quoted_in and not has_report:
        yield _discrepancy("PET_CT_REPORT_MISSING", documents=", ".join(quoted_in))


def _check_missing_documents(extracted: Sequence[ExtractedDocument]) -> Iterator[Discrepancy]:
    """Only reports the document. The decision checks whether a required fact is now missing."""
    for document in extracted:
        if document.facts is None:
            yield _discrepancy(
                "DOCUMENT_NOT_REVIEWED", document=document.name, reason=document.missing_reason
            )


def _stated_values(
    extracted: Sequence[ExtractedDocument], read: Callable[[DocumentFacts], Any]
) -> list[tuple[str, Any]]:
    """Each document's name and value, for the documents that state one."""
    values = [(item.name, read(item.facts)) for item in extracted if item.facts is not None]
    return [(name, value) for name, value in values if value is not None]


def _describe(stated: Sequence[tuple[str, Any]]) -> str:
    return ", ".join(
        f"{value:g} ({name})" if isinstance(value, float) else f"{value} ({name})"
        for name, value in stated
    )
