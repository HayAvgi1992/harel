"""Decides APPROVE or MANUAL_REVIEW from verified facts and clinical rules (DECISIONS §3, §6)."""

import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from priorauth import config
from priorauth.clinical_rules import (
    ClinicalRules,
    ReferenceRangeTest,
    ReportConclusionTest,
)
from priorauth.consistency import Discrepancy
from priorauth.extraction import ExtractedDocument
from priorauth.identity import Identity
from priorauth.schemas import Check, Citation, Cited, LabResult, Status

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Failure:
    """One reason the case can't be approved."""

    description: str
    # The facts whose absence caused it, if that's the reason.
    missing_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class Decision:
    """The status and everything that explains it."""

    checks: tuple[Check, ...]
    failures: tuple[Failure, ...]
    # None when the coagulation results are missing or can't be judged.
    coagulation_status: str | None
    # The stated reason for choosing the procedure. One that refers to the location comes first.
    procedure_rationale: Cited[str] | None

    @property
    def status(self) -> Status:
        return Status.MANUAL_REVIEW if self.failures else Status.APPROVE


@dataclass(frozen=True)
class _Fact:
    """A verified value and the name of the document that states it."""

    document: str
    cited: Cited

    @property
    def value(self) -> Any:
        return self.cited.value


@dataclass(frozen=True)
class _Outcome:
    """What one rule found: why it failed, if it did, and the facts it looked at."""

    failures: Sequence[Failure]
    evidence: Sequence[_Fact]


def decide(
    extracted: Sequence[ExtractedDocument],
    identities: Sequence[Identity],
    discrepancies: Sequence[Discrepancy],
    rules: ClinicalRules,
) -> Decision:
    """Approve only if nothing failed, nothing required is missing and nothing is inconsistent.

    `extracted` must already be verified.
    """
    logger.info("Decision started: %d document(s)", len(extracted))
    tests = {test.name: _check_test(extracted, test, rules) for test in rules.required_tests}
    outcomes = {
        "C1": _check_suspicious_nodule(extracted, rules),
        "C2": _check_sampling_recommended(extracted),
        "C3": _check_procedure(extracted, rules),
        "C4": _Outcome(
            failures=[failure for test in tests.values() for failure in test.failures],
            evidence=[fact for test in tests.values() for fact in test.evidence],
        ),
    }
    other_failures = [
        *_missing_identity(extracted, identities),
        *_unknown_document_types(extracted),
        *(Failure(item.description) for item in discrepancies if item.is_material),
    ]
    decision = Decision(
        checks=tuple(_to_check(check_id, outcome) for check_id, outcome in outcomes.items()),
        failures=(
            *(failure for outcome in outcomes.values() for failure in outcome.failures),
            *other_failures,
        ),
        coagulation_status=_coagulation_status(extracted, rules),
        procedure_rationale=next((fact.cited for fact in _rationales(extracted, rules)), None),
    )
    # The failures themselves quote clinical values, so only their number is logged.
    logger.info(
        "Decision stopped: %s; failed checks: %s; other failures: %d",
        decision.status,
        ", ".join(check.id for check in decision.checks if not check.passed) or "none",
        len(other_failures),
    )
    return decision


def _to_check(check_id: str, outcome: _Outcome) -> Check:
    return Check(
        id=check_id,
        description=config.Decision.CHECKS[check_id],
        passed=not outcome.failures,
        citations=[
            Citation(document=fact.document, page=fact.cited.page, quote=fact.cited.quote)
            for fact in outcome.evidence
        ],
    )


# --- The approval criteria ---


def _check_suspicious_nodule(
    extracted: Sequence[ExtractedDocument], rules: ClinicalRules
) -> _Outcome:
    nodules = _facts(extracted, "nodule_lobe") + _facts(extracted, "nodule_dimensions_mm")
    categories = _facts(extracted, "lung_rads")
    suspicious = rules.lung_rads.suspicious_categories
    failures = []
    if not nodules:
        failures.append(_missing(extracted, "nodule_lobe", "nodule_dimensions_mm"))
    if not categories:
        failures.append(_missing(extracted, "lung_rads"))
    failures += [
        Failure(
            config.Decision.NOT_SUSPICIOUS.format(
                category=fact.value, document=fact.document, suspicious=", ".join(suspicious)
            )
        )
        for fact in categories
        if fact.value.upper() not in suspicious
    ]
    return _Outcome(failures, categories + nodules)


def _check_sampling_recommended(extracted: Sequence[ExtractedDocument]) -> _Outcome:
    recommendations = _facts(extracted, "tissue_sampling_recommended")
    if not recommendations:
        return _Outcome([_missing(extracted, "tissue_sampling_recommended")], [])
    # One document advising against it is enough doubt for a human to look.
    failures = [
        Failure(config.Decision.SAMPLING_NOT_RECOMMENDED.format(document=fact.document))
        for fact in recommendations
        if not fact.value
    ]
    return _Outcome(failures, recommendations)


def _check_procedure(extracted: Sequence[ExtractedDocument], rules: ClinicalRules) -> _Outcome:
    # Notes can mention codes and procedures that aren't requested, so only the form counts.
    request = _of_type(extracted, config.Decision.REQUEST_DOCUMENT_TYPE)
    source = rules.document_types[config.Decision.REQUEST_DOCUMENT_TYPE]
    procedures = _facts(request, "procedure")
    cpt_codes = _facts(request, "cpt_codes")
    biopsy_codes = [fact for fact in cpt_codes if fact.value == rules.procedure.biopsy_cpt_code]
    unexpected_codes = [
        fact for fact in cpt_codes if fact.value not in rules.procedure.expected_cpt_codes
    ]
    rationales = _rationales(extracted, rules)
    located = [fact for fact in rationales if _refers_to_location(fact, rules)]

    failures = []
    if not procedures:
        failures.append(_missing(extracted, "procedure", source=source))
    if not cpt_codes:
        failures.append(_missing(extracted, "cpt_codes", source=source))
    elif not biopsy_codes:
        failures.append(
            Failure(
                config.Decision.BIOPSY_NOT_REQUESTED.format(
                    cpt_code=rules.procedure.biopsy_cpt_code
                )
            )
        )
    failures += [
        Failure(config.Decision.UNEXPECTED_CPT_CODE.format(cpt_code=fact.value))
        for fact in unexpected_codes
    ]
    if cpt_codes:
        # The dropped code could be an unexpected one. With no codes left, it's already reported.
        failures += [
            Failure(
                config.Decision.UNVERIFIED_CPT_CODE.format(document=document.name), ("cpt_codes",)
            )
            for document in request
            if "cpt_codes" in document.dropped_fields
        ]
    if not rationales:
        failures.append(_missing(extracted, "procedure_rationale"))
    elif not located:
        failures.append(Failure(config.Decision.LOCATION_NOT_IN_RATIONALE))
    return _Outcome(
        failures, procedures + biopsy_codes + unexpected_codes + (located or rationales)
    )


def _rationales(extracted: Sequence[ExtractedDocument], rules: ClinicalRules) -> list[_Fact]:
    """The stated reasons for choosing the procedure, those that refer to the location first."""
    return sorted(
        _facts(extracted, "procedure_rationale"),
        key=lambda fact: not _refers_to_location(fact, rules),
    )


def _refers_to_location(rationale: _Fact, rules: ClinicalRules) -> bool:
    terms = "|".join(map(re.escape, rules.procedure.location_terms))
    return bool(re.search(rf"\b(?:{terms})\b", rationale.cited.quote, re.IGNORECASE))


def _check_test(
    extracted: Sequence[ExtractedDocument],
    test: ReferenceRangeTest | ReportConclusionTest,
    rules: ClinicalRules,
) -> _Outcome:
    source = rules.document_types[test.document_type]
    if not _of_type(extracted, test.document_type):
        failure = config.Decision.MISSING_TEST_DOCUMENT.format(test=test.name, source=source)
        return _Outcome([_with_lost_sources(failure, extracted)], [])
    if isinstance(test, ReferenceRangeTest):
        return _check_reference_ranges(extracted, test, source)
    return _check_report_conclusion(extracted, test, source)


def _check_reference_ranges(
    extracted: Sequence[ExtractedDocument], test: ReferenceRangeTest, source: str
) -> _Outcome:
    reports = _of_type(extracted, test.document_type)
    failures = []
    evidence = []
    for lab_test in test.lab_tests:
        results = _lab_results(reports, lab_test)
        evidence += results
        if not results:
            failures.append(
                _missing(extracted, "lab_results", source=source, label=f"{lab_test} result")
            )
        for fact in results:
            is_normal = _is_within_range(fact.value)
            if is_normal is None:
                failures.append(
                    Failure(
                        config.Decision.RANGE_UNREADABLE.format(
                            test=lab_test, document=fact.document
                        )
                    )
                )
            elif not is_normal:
                failures.append(
                    Failure(
                        config.Decision.OUT_OF_RANGE.format(
                            test=lab_test,
                            value=fact.value.value,
                            document=fact.document,
                            range=fact.value.reference_range,
                        )
                    )
                )
    return _Outcome(failures, evidence)


def _check_report_conclusion(
    extracted: Sequence[ExtractedDocument], test: ReportConclusionTest, source: str
) -> _Outcome:
    reports = _of_type(extracted, test.document_type)
    conclusions = _facts(reports, "can_tolerate_procedure")
    failures = [
        Failure(config.Decision.CANNOT_TOLERATE.format(document=fact.document))
        for fact in conclusions
        if not fact.value
    ]
    if not conclusions:
        failures.append(_missing(extracted, "can_tolerate_procedure", source=source))
    evidence = conclusions
    for field in test.required_facts:
        facts = _facts(reports, field)
        evidence += facts
        if not facts:
            failures.append(_missing(extracted, field, source=source))
    return _Outcome(failures, evidence)


# --- Derived values ---


def _coagulation_status(extracted: Sequence[ExtractedDocument], rules: ClinicalRules) -> str | None:
    """Normal if every test is within range, Abnormal if any is outside, otherwise unknown."""
    for test in rules.required_tests:
        if test.name == config.Decision.COAGULATION_TEST and isinstance(test, ReferenceRangeTest):
            reports = _of_type(extracted, test.document_type)
            found = [_lab_results(reports, lab_test) for lab_test in test.lab_tests]
            normal = [_is_within_range(fact.value) for results in found for fact in results]
            if False in normal:
                return config.Decision.COAGULATION_ABNORMAL
            if all(found) and None not in normal:
                return config.Decision.COAGULATION_NORMAL
    return None


def _lab_results(reports: Sequence[ExtractedDocument], lab_test: str) -> list[_Fact]:
    return [
        fact
        for fact in _facts(reports, "lab_results")
        if fact.value.test.strip().casefold() == lab_test.casefold()
    ]


def _is_within_range(result: LabResult) -> bool | None:
    """Compare a result with the range the lab printed. None if the range can't be read."""
    printed = result.reference_range.strip()
    if match := config.Decision.TWO_SIDED_RANGE.fullmatch(printed):
        low, high = map(float, match.groups())
        return low <= result.value <= high if low <= high else None
    if match := config.Decision.ONE_SIDED_RANGE.fullmatch(printed):
        return config.Decision.COMPARISONS[match[1]](result.value, float(match[2]))
    return None


# --- Required facts ---


def _missing_identity(
    extracted: Sequence[ExtractedDocument], identities: Sequence[Identity]
) -> list[Failure]:
    return [
        _with_lost_sources(config.Decision.MISSING.format(label=label), extracted)
        for field, label in config.Decision.REQUIRED_IDENTITY.items()
        if all(getattr(identity, field) is None for identity in identities)
    ]


def _unknown_document_types(extracted: Sequence[ExtractedDocument]) -> list[Failure]:
    return [
        Failure(
            config.Decision.UNKNOWN_DOCUMENT_TYPE.format(document=document.name), ("document_type",)
        )
        for document in extracted
        if document.facts is not None and document.facts.document_type is None
    ]


def _missing(
    documents: Sequence[ExtractedDocument],
    *fields: str,
    source: str | None = None,
    label: str | None = None,
) -> Failure:
    """A failure for facts that no document states, called by the first field's label."""
    label = label or config.Decision.FACT_LABELS.get(fields[0], fields[0])
    if source is None:
        description = config.Decision.MISSING.format(label=label)
    else:
        description = config.Decision.MISSING_FROM.format(label=label, source=source)
    return _with_lost_sources(description, documents, fields)


def _with_lost_sources(
    description: str, documents: Sequence[ExtractedDocument], fields: tuple[str, ...] = ()
) -> Failure:
    """Name the documents where the missing facts could have been (DECISIONS §4)."""
    unverified = [
        document.name for document in documents if set(fields) & set(document.dropped_fields)
    ]
    not_reviewed = [document.name for document in documents if document.facts is None]
    notes = []
    if unverified:
        notes.append(config.Decision.UNVERIFIED_IN.format(documents=", ".join(unverified)))
    if not_reviewed:
        notes.append(config.Decision.NOT_REVIEWED.format(documents=", ".join(not_reviewed)))
    if notes:
        description = f"{description} ({'; '.join(notes)})"
    return Failure(description, fields)


def _of_type(extracted: Sequence[ExtractedDocument], document_type: str) -> list[ExtractedDocument]:
    return [
        document
        for document in extracted
        if document.facts is not None
        and document.facts.document_type is not None
        and document.facts.document_type.value == document_type
    ]


def _facts(extracted: Sequence[ExtractedDocument], field: str) -> list[_Fact]:
    """Every stated value of a field, whether the field holds one value or a list."""
    facts = []
    for document in extracted:
        stated = getattr(document.facts, field, None)
        if stated is not None:
            values = stated if isinstance(stated, list) else [stated]
            facts += [_Fact(document.name, cited) for cited in values]
    return facts
