"""Loads and validates clinical_rules.toml (DECISIONS §6, §10)."""

import tomllib
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, ValidationError, field_validator, model_validator

from priorauth import config
from priorauth.schemas import DocumentFacts, StrictModel

# An empty list would silently switch a rule off, so it's rejected everywhere.
NonEmptyList = Annotated[list[str], Field(min_length=1)]


class ClinicalRulesError(ValueError):
    """The clinical rules file is missing or invalid."""


class LungRadsRule(StrictModel):
    source: str
    suspicious_categories: NonEmptyList


class ProcedureRule(StrictModel):
    biopsy_cpt_code: str
    additional_lobe_cpt_code: str
    expected_cpt_codes: NonEmptyList
    location_terms: NonEmptyList

    @model_validator(mode="after")
    def _own_codes_are_expected(self) -> "ProcedureRule":
        for code in (self.biopsy_cpt_code, self.additional_lobe_cpt_code):
            if code not in self.expected_cpt_codes:
                raise ValueError(f"CPT code {code} is missing from expected_cpt_codes")
        return self


class ReferenceRangeTest(StrictModel):
    name: str
    document_type: str
    ok_when: Literal["within_reference_range"]
    lab_tests: NonEmptyList


class ReportConclusionTest(StrictModel):
    name: str
    document_type: str
    ok_when: Literal["report_conclusion"]
    required_facts: list[str] = []

    @field_validator("required_facts")
    @classmethod
    def _facts_exist(cls, facts: list[str]) -> list[str]:
        unknown = [fact for fact in facts if fact not in DocumentFacts.model_fields]
        if unknown:
            raise ValueError(f"unknown facts: {', '.join(unknown)}")
        return facts


RequiredTest = Annotated[ReferenceRangeTest | ReportConclusionTest, Field(discriminator="ok_when")]


class ClinicalRules(StrictModel):
    lung_rads: LungRadsRule
    procedure: ProcedureRule
    document_types: Annotated[dict[str, str], Field(min_length=1)]
    required_tests: Annotated[list[RequiredTest], Field(min_length=1)]

    @model_validator(mode="after")
    def _tests_use_known_document_types(self) -> "ClinicalRules":
        for test in self.required_tests:
            if test.document_type not in self.document_types:
                raise ValueError(
                    f"required test {test.name!r} uses unknown document type {test.document_type!r}"
                )
        return self


def load_clinical_rules(path: Path = config.ClinicalRules.RULES_FILE) -> ClinicalRules:
    """Read the clinical rules, raising ClinicalRulesError if they can't be used."""
    try:
        return ClinicalRules.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except ValidationError as error:
        problems = "; ".join(
            ": ".join(filter(None, [".".join(map(str, item["loc"])), item["msg"]]))
            for item in error.errors()
        )
        raise ClinicalRulesError(f"invalid clinical rules in {path.name}: {problems}") from error
    except (OSError, ValueError) as error:
        raise ClinicalRulesError(f"cannot read clinical rules in {path.name}: {error}") from error
