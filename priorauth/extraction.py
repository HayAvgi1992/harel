"""Extracts facts from each redacted document and verifies their quotes (DECISIONS §5, §10)."""

import logging
import re
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import Any

from anthropic import Anthropic, AnthropicError, APIStatusError
from pydantic import ValidationError

from priorauth import config
from priorauth.ingestion import Document
from priorauth.schemas import Cited, DocumentFacts, LabResult, MalignancyRisk
from priorauth.settings import Settings

logger = logging.getLogger(__name__)


class _UnusableAnswerError(Exception):
    """The LLM answered, but without a complete set of facts."""


@dataclass(frozen=True)
class ExtractedDocument:
    """One document's facts. Without facts, all of them are missing and the reason says why."""

    name: str
    facts: DocumentFacts | None = None
    missing_reason: str | None = None
    # Names of the fields that lost a value because it couldn't be verified.
    dropped_fields: tuple[str, ...] = ()


def extract_facts(
    documents: Sequence[Document],
    document_types: Mapping[str, str],
    client: Anthropic,
    settings: Settings,
) -> list[ExtractedDocument]:
    """Extract every readable document's facts in parallel, keeping the documents' order.

    The documents must already be redacted. A failed document is recorded, never raised.
    """
    logger.info("Extraction started: %d document(s)", len(documents))
    system_prompt = config.Extraction.SYSTEM_PROMPT.format(
        document_types="\n".join(f"- {key}: {label}" for key, label in document_types.items())
    )

    def extract(position: int, document: Document) -> ExtractedDocument:
        if document.unreadable_reason is not None:
            return ExtractedDocument(document.name, missing_reason=document.unreadable_reason)
        label = f"document {position} of {len(documents)}"
        return _extract_with_retry(document, label, system_prompt, client, settings)

    with ThreadPoolExecutor(max_workers=max(len(documents), 1)) as executor:
        extracted = list(executor.map(extract, range(1, len(documents) + 1), documents))

    missing = sum(document.facts is None for document in extracted)
    logger.info(
        "Extraction stopped: %d document(s) with facts, %d without",
        len(extracted) - missing,
        missing,
    )
    return extracted


def verify_facts(
    extracted: Sequence[ExtractedDocument],
    documents: Sequence[Document],
    document_types: Mapping[str, str],
) -> list[ExtractedDocument]:
    """Drop every value that its quote doesn't support.

    The quote must be on the cited page of the text that was sent. A number or code must also
    appear in its quote, because a real quote could come with a wrong value.

    `documents` are the same redacted documents that were given to `extract_facts`. A document
    type outside `document_types` is dropped too.
    """
    logger.info("Verification started: %d document(s)", len(extracted))
    verified = []
    for position, (item, document) in enumerate(zip(extracted, documents, strict=True), start=1):
        if item.facts is not None:
            item = _verify_document(item, item.facts, document, document_types)
        if item.dropped_fields:
            logger.warning(
                "Verification of document %d of %d: dropped values of %s",
                position,
                len(extracted),
                ", ".join(item.dropped_fields),
            )
        verified.append(item)
    logger.info("Verification stopped: all documents checked")
    return verified


def _verify_document(
    extracted: ExtractedDocument,
    facts: DocumentFacts,
    document: Document,
    document_types: Mapping[str, str],
) -> ExtractedDocument:
    pages = {page.number: _normalize_whitespace(page.text) for page in document.pages}

    def is_verified(field: str, cited: Cited) -> bool:
        quote = _normalize_whitespace(cited.quote)
        # An empty quote would be "found" in any text.
        if not quote or quote not in pages.get(cited.page, ""):
            return False
        return _quote_states_value(quote, field, cited.value)

    kept = {}
    dropped = []
    for field in DocumentFacts.model_fields:
        value = getattr(facts, field)
        if isinstance(value, list):
            kept[field] = [cited for cited in value if is_verified(field, cited)]
        else:
            kept[field] = value if value is not None and is_verified(field, value) else None
        if kept[field] != value:
            dropped.append(field)

    document_type = kept["document_type"]
    if document_type is not None and document_type.value not in document_types:
        kept["document_type"] = None
        dropped.append("document_type")
    return replace(extracted, facts=facts.model_copy(update=kept), dropped_fields=tuple(dropped))


def _quote_states_value(quote: str, field: str, value: Any) -> bool:
    """Whether a number or code appears in its quote. Other values are left to a human."""
    if isinstance(value, bool):
        return True
    if isinstance(value, int | float):
        return value in _numbers(quote)
    if isinstance(value, list):
        return set(value) <= _numbers(quote)
    if isinstance(value, MalignancyRisk):
        return value.percent in _numbers(quote)
    if isinstance(value, LabResult):
        return _has_word(quote, value.test) and (
            {value.value} | _numbers(value.reference_range) <= _numbers(quote)
        )
    if field in config.Extraction.CODE_FIELDS:
        return _has_word(quote, value)
    return True


def _numbers(text: str) -> set[float]:
    """The numbers in a text, without digits that belong to a name, such as the 1 in FEV1."""
    text = re.sub(r"(?<=\d)[ ]?[x×][ ]?(?=\d)", " ", text, flags=re.IGNORECASE)
    return {float(number) for number in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)}


def _has_word(text: str, word: str) -> bool:
    """Whether the word appears on its own, so that "4" isn't found in "4B"."""
    word = _normalize_whitespace(word)
    return bool(word) and bool(
        re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags=re.IGNORECASE)
    )


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def _extract_with_retry(
    document: Document, label: str, system_prompt: str, client: Anthropic, settings: Settings
) -> ExtractedDocument:
    reason = ""
    for attempt in range(1, config.Extraction.MAX_ATTEMPTS + 1):
        logger.info("Extraction of %s: attempt %d started", label, attempt)
        try:
            facts = _call_llm(document, system_prompt, client, settings)
        except _UnusableAnswerError as error:
            reason = str(error)
        except ValidationError:
            reason = config.Extraction.INVALID_ANSWER_REASON
        except AnthropicError as error:
            reason = _api_error_reason(error)
            if isinstance(error, APIStatusError):
                logger.warning(
                    "Extraction of %s: API status %d, request id %s",
                    label,
                    error.status_code,
                    error.request_id,
                )
        else:
            logger.info("Extraction of %s: attempt %d succeeded", label, attempt)
            return ExtractedDocument(document.name, facts)
        logger.warning("Extraction of %s: attempt %d failed: %s", label, attempt, reason)
    return ExtractedDocument(
        document.name,
        missing_reason=config.Extraction.FAILED_REASON.format(
            attempts=config.Extraction.MAX_ATTEMPTS, reason=reason
        ),
    )


def _api_error_reason(error: AnthropicError) -> str:
    """Explain an API error in our own words: its message could contain document text."""
    if config.Extraction.NO_CREDIT_API_MESSAGE in str(error):
        return config.Extraction.NO_CREDIT_REASON
    for error_type, reason in config.Extraction.API_ERROR_REASONS:
        if isinstance(error, error_type):
            return reason
    if isinstance(error, APIStatusError):
        return config.Extraction.REJECTED_REASON.format(status=error.status_code)
    return config.Extraction.OTHER_ERROR_REASON.format(error_type=type(error).__name__)


def _call_llm(
    document: Document, system_prompt: str, client: Anthropic, settings: Settings
) -> DocumentFacts:
    response = client.messages.parse(
        model=settings.model,
        max_tokens=config.Extraction.MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": _document_prompt(document)}],
        output_config={"effort": settings.effort},
        output_format=DocumentFacts,
    )
    # A refused, truncated or schema-failed answer still arrives as a normal response.
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        other = config.Extraction.OTHER_STOP_REASON.format(stop_reason=response.stop_reason)
        raise _UnusableAnswerError(config.Extraction.STOP_REASONS.get(response.stop_reason, other))
    return response.parsed_output


def _document_prompt(document: Document) -> str:
    """The document's text with page numbers. Its file name is never included."""
    pages = "\n".join(
        f'<page number="{page.number}">\n{page.text}\n</page>' for page in document.pages
    )
    return f"<document>\n{pages}\n</document>"
