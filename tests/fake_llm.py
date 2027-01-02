"""Fake Claude client returning prepared answers, so tests need no credentials (DECISIONS §8)."""

from collections.abc import Mapping, Sequence
from threading import Lock
from types import SimpleNamespace
from typing import Any

from priorauth.schemas import DocumentFacts


def make_facts(**values: Any) -> DocumentFacts:
    """Facts of a document that states only the given values."""
    empty = {
        name: [] if str(field.annotation).startswith("list") else None
        for name, field in DocumentFacts.model_fields.items()
    }
    return DocumentFacts.model_validate(empty | values)


class FakeLLM:
    """Stands in for `anthropic.Anthropic`.

    Answers are keyed by a text that appears in one document only, because parallel calls
    arrive in no fixed order. Each key has one answer per attempt: facts, an exception to
    raise, or a stop reason for an answer without facts.
    """

    def __init__(self, answers: Mapping[str, Sequence[DocumentFacts | Exception | str]]):
        self.messages = self
        self.requests: list[dict[str, Any]] = []
        self._answers = {key: list(attempts) for key, attempts in answers.items()}
        self._lock = Lock()

    def parse(self, **request: Any) -> SimpleNamespace:
        prompt = request["messages"][0]["content"]
        with self._lock:
            self.requests.append(request)
            [key] = [key for key in self._answers if key in prompt]
            answer = self._answers[key].pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, str):
            return SimpleNamespace(stop_reason=answer, parsed_output=None)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=answer)
