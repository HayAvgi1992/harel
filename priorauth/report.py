"""Builds the output from the decision and the verified facts (DECISIONS §7)."""

import logging
from collections.abc import Iterator, Sequence
from typing import Any

from priorauth import config
from priorauth.clinical_rules import ClinicalRules
from priorauth.consistency import Discrepancy
from priorauth.decision import Decision
from priorauth.extraction import ExtractedDocument
from priorauth.identity import Identity
from priorauth.ingestion import Document
from priorauth.schemas import (
    ClinicalSummary,
    ExtractedDetails,
    NonCriticalGap,
    Patient,
    Recommendation,
    Request,
    ReviewResult,
    RiskScore,
    Status,
)

logger = logging.getLogger(__name__)


def build_report(
    documents: Sequence[Document],
    extracted: Sequence[ExtractedDocument],
    identities: Sequence[Identity],
    discrepancies: Sequence[Discrepancy],
    decision: Decision,
    rules: ClinicalRules,
) -> ReviewResult:
    """Assemble the output. The status is the decision's and is never changed here.

    `documents`, `extracted` and `identities` are in the same order.
    """
    logger.info("Report started")
    request = Request(
        procedure=_value(extracted, "procedure"),
        cpt_codes=_values(extracted, "cpt_codes"),
        requested_date=_value(extracted, "requested_date"),
    )
    summary = ClinicalSummary(
        finding=_finding(extracted, decision),
        nodule_size=_nodule_size(extracted),
        lung_rads=_value(extracted, "lung_rads"),
        suv_max=_value(extracted, "suv_max"),
        fev1_percent=_value(extracted, "fev1_percent"),
        dlco_percent=_value(extracted, "dlco_percent"),
        coagulation_status=decision.coagulation_status,
    )
    rationale = decision.procedure_rationale
    details = ExtractedDetails(
        requesting_physician=_value(extracted, "requesting_physician"),
        facility=_value(extracted, "facility"),
        diagnoses=_values(extracted, "diagnoses"),
        nodule_characteristics=_values(extracted, "nodule_characteristics"),
        pet_ct_findings=_values(extracted, "pet_ct_findings"),
        malignancy_risks=[
            RiskScore(model=risk.model, percent=risk.percent)
            for risk in _values(extracted, "malignancy_risks")
        ],
        procedure_rationale=rationale.value if rationale else None,
    )
    result = ReviewResult(
        case_id=_agreed(identities, "case_number"),
        patient=Patient(
            name=_agreed(identities, "name"),
            date_of_birth=_agreed(identities, "date_of_birth"),
            mrn=_agreed(identities, "mrn"),
        ),
        request=request,
        clinical_summary=summary,
        recommendation=Recommendation(
            status=decision.status, reason=_reason(decision, request, summary, details, rules)
        ),
        non_critical_gaps=[
            *(
                NonCriticalGap(code=item.code, description=item.description)
                for item in discrepancies
                if not item.is_material
            ),
            *_find_gaps(documents, extracted, identities, decision),
        ],
        checks=list(decision.checks),
        extracted_details=details,
    )
    logger.info(
        "Report stopped: built with non-critical gaps: %s",
        ", ".join(gap.code for gap in result.non_critical_gaps) or "none",
    )
    return result


# --- Texts ---


def _reason(
    decision: Decision,
    request: Request,
    summary: ClinicalSummary,
    details: ExtractedDetails,
    rules: ClinicalRules,
) -> str:
    if decision.status is not Status.APPROVE:
        return config.Report.MANUAL_REVIEW_REASON.format(
            failures="; ".join(failure.description for failure in decision.failures)
        )
    risks = ", ".join(f"{risk.model} {risk.percent:g}%" for risk in details.malignancy_risks)
    nodule_details = [summary.nodule_size, f"Lung-RADS {summary.lung_rads}"]
    return config.Report.APPROVE_REASON.format(
        finding=summary.finding,
        nodule_details=", ".join(filter(None, nodule_details)),
        procedure=request.procedure,
        # The verified quote, not the LLM's own wording of it.
        rationale=" ".join(decision.procedure_rationale.quote.split()).rstrip("."),
        risks=config.Report.RISKS.format(risks=risks) if risks else "",
        tests=", ".join(test.name for test in rules.required_tests),
    )


def _finding(extracted: Sequence[ExtractedDocument], decision: Decision) -> str | None:
    """E.g. "Suspicious right upper lobe pulmonary nodule". None if no nodule was found."""
    lobe = _value(extracted, "nodule_lobe")
    if lobe is None and _nodule_size(extracted) is None:
        return None
    is_suspicious = any(check.id == "C1" and check.passed for check in decision.checks)
    words = [config.Report.SUSPICIOUS if is_suspicious else None, lobe, config.Report.NODULE]
    finding = " ".join(filter(None, words))
    return finding[0].upper() + finding[1:]


def _nodule_size(extracted: Sequence[ExtractedDocument]) -> str | None:
    dimensions = _value(extracted, "nodule_dimensions_mm")
    return f"{' x '.join(f'{size:g}' for size in dimensions)} mm" if dimensions else None


# --- Non-critical gaps ---


def _find_gaps(
    documents: Sequence[Document],
    extracted: Sequence[ExtractedDocument],
    identities: Sequence[Identity],
    decision: Decision,
) -> Iterator[NonCriticalGap]:
    if _agreed(identities, "case_number") is None:
        yield _gap("CASE_NUMBER_UNKNOWN")

    labels = config.Report.FACT_LABELS
    # These already appear in the reason: the case couldn't be approved without them.
    critical = {field for failure in decision.failures for field in failure.missing_fields}
    dropped = {field for document in extracted for field in document.dropped_fields}
    for field in config.Report.OPTIONAL_FIELDS:
        # A dropped value gets its own gap below, which says more.
        if not _values(extracted, field) and field not in dropped | critical:
            yield _gap("FACT_MISSING", label=labels[field])

    for document in extracted:
        for field in document.dropped_fields:
            if field not in critical:
                yield _gap("UNVERIFIED_VALUE_DROPPED", label=labels[field], document=document.name)

    for document, item in zip(documents, extracted, strict=True):
        if item.facts is None:
            # The whole document is already reported as not reviewed.
            continue
        for page in document.pages:
            if not page.text.strip():
                yield _gap("PAGE_WITHOUT_TEXT", page=page.number, document=document.name)


def _gap(code: str, **details: object) -> NonCriticalGap:
    return NonCriticalGap(
        code=code, description=config.Report.GAP_DESCRIPTIONS[code].format(**details)
    )


# --- Choosing values ---


def _agreed(identities: Sequence[Identity], field: str) -> Any:
    """The value, if all documents that state one agree. We never pick one of two patients."""
    stated = [getattr(identity, field) for identity in identities]
    stated = [value for value in stated if value is not None]
    return stated[0] if len({str(value).casefold() for value in stated}) == 1 else None


def _value(extracted: Sequence[ExtractedDocument], field: str) -> Any:
    return next(iter(_values(extracted, field)), None)


def _values(extracted: Sequence[ExtractedDocument], field: str) -> list[Any]:
    """A field's distinct values, from the document that is the authority on it if it has any."""
    is_request_only = field in config.Report.REQUEST_ONLY_FIELDS
    source = (
        config.Decision.REQUEST_DOCUMENT_TYPE
        if is_request_only
        else config.Report.SOURCES.get(field)
    )
    from_source = []
    from_others = []
    for document in extracted:
        if document.facts is None:
            continue
        document_type = document.facts.document_type
        is_source = document_type is not None and document_type.value == source
        stated = getattr(document.facts, field) or []
        for cited in stated if isinstance(stated, list) else [stated]:
            values = from_source if is_source else from_others
            if cited.value not in values:
                values.append(cited.value)
    return from_source if from_source or is_request_only else from_others
