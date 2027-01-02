"""Data models: the facts extracted from each document, and the output contract.

See DECISIONS §3, §5 and §7.
"""

from datetime import date
from enum import StrEnum
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

ValueT = TypeVar("ValueT")

Lobe = Literal[
    "right upper lobe",
    "right middle lobe",
    "right lower lobe",
    "left upper lobe",
    "left lower lobe",
]

# Whole numbers are written as 62, not 62.0, to match the required output.
OutputNumber = Annotated[
    float,
    PlainSerializer(
        lambda value: int(value) if value.is_integer() else value, return_type=int | float
    ),
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Facts extracted from one document (the LLM's answer) ---


class Cited(StrictModel, Generic[ValueT]):
    """A value with the verbatim quote that supports it.

    The document isn't part of the LLM's answer: each call covers one document, so code
    already knows which one it is.
    """

    quote: str = Field(description="Verbatim text from the document that states the value")
    page: int = Field(description="Number of the page the quote is on")
    value: ValueT


class MalignancyRisk(StrictModel):
    model: str = Field(description="Name of the risk model, e.g. Brock")
    percent: float


class LabResult(StrictModel):
    test: str = Field(description="Test name as printed, e.g. INR")
    value: float
    reference_range: str = Field(
        description="Reference range as printed next to the result, or an empty string if none"
    )


class DocumentFacts(StrictModel):
    """Everything the LLM extracts from a single document.

    Fields have no defaults on purpose: the LLM must answer each one, with null or an empty
    list when the document doesn't state it. An optional field could be skipped silently.
    List fields also keep the schema within the API's limit on nullable fields (DECISIONS §5).
    """

    document_type: Cited[str] | None = Field(
        description="Identifier of the document's type, with its title line as the quote"
    )

    requesting_physician: Cited[str] | None
    facility: Cited[str] | None = Field(
        description="Facility where the requested procedure will be performed"
    )
    procedure: Cited[str] | None = Field(description="Requested procedure")
    cpt_codes: list[Cited[str]] = Field(description="Requested CPT codes, digits only")
    diagnoses: list[Cited[str]] = Field(
        description="Diagnoses listed on the request, each with its ICD-10 code"
    )
    requested_date: Cited[date] | None = Field(description="Requested date of service")
    stated_age: Cited[int] | None = Field(description="Patient's age in years, as stated")

    nodule_lobe: Cited[Lobe] | None = Field(
        description="Lobe of the main nodule, the one the request is about"
    )
    nodule_dimensions_mm: Cited[list[float]] | None = Field(
        description="Overall dimensions of the main nodule in mm, in the order stated"
    )
    nodule_characteristics: list[Cited[str]] = Field(
        description="Characteristics of the main nodule, e.g. spiculated margins"
    )
    lung_rads: Cited[str] | None = Field(description="Lung-RADS category only, e.g. 4B")
    pet_ct_findings: list[Cited[str]] = Field(description="Documented PET-CT results")
    suv_max: Cited[float] | None
    malignancy_risks: list[Cited[MalignancyRisk]]

    fev1_percent: Cited[float] | None = Field(
        description="FEV1 in percent of predicted, before bronchodilator"
    )
    dlco_percent: Cited[float] | None = Field(description="DLCO in percent of predicted")
    can_tolerate_procedure: Cited[bool] | None = Field(
        description="The pulmonary function report's own conclusion on whether the patient "
        "can tolerate the procedure"
    )
    lab_results: list[Cited[LabResult]]

    tissue_sampling_recommended: Cited[bool] | None = Field(
        description="Whether the document recommends tissue sampling or a biopsy"
    )
    procedure_rationale: Cited[str] | None = Field(
        description="Stated reason for choosing the requested procedure, quoting the part that "
        "refers to the lesion's location if there is one"
    )


# --- Output contract (DECISIONS §7) ---


class Status(StrEnum):
    APPROVE = "APPROVE"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class Citation(StrictModel):
    document: str
    page: int
    quote: str


class Patient(StrictModel):
    name: str | None = None
    date_of_birth: date | None = None
    mrn: str | None = None


class Request(StrictModel):
    procedure: str | None = None
    cpt_codes: list[str] = []
    requested_date: date | None = None


class ClinicalSummary(StrictModel):
    finding: str | None = None
    nodule_size: str | None = None
    lung_rads: str | None = None
    suv_max: OutputNumber | None = None
    fev1_percent: OutputNumber | None = None
    dlco_percent: OutputNumber | None = None
    coagulation_status: str | None = None


class Recommendation(StrictModel):
    status: Status
    reason: str


class NonCriticalGap(StrictModel):
    code: str
    description: str


class Check(StrictModel):
    id: Literal["C1", "C2", "C3", "C4"]
    description: str
    passed: bool
    citations: list[Citation] = []


class RiskScore(StrictModel):
    model: str
    percent: OutputNumber


class ExtractedDetails(StrictModel):
    requesting_physician: str | None = None
    facility: str | None = None
    diagnoses: list[str] = []
    nodule_characteristics: list[str] = []
    pet_ct_findings: list[str] = []
    malignancy_risks: list[RiskScore] = []
    procedure_rationale: str | None = None


class ReviewResult(StrictModel):
    """The output JSON: the required keys exactly as specified, then our three additions."""

    case_id: str | None = None
    patient: Patient = Patient()
    request: Request = Request()
    clinical_summary: ClinicalSummary = ClinicalSummary()
    recommendation: Recommendation

    non_critical_gaps: list[NonCriticalGap] = []
    checks: list[Check] = []
    extracted_details: ExtractedDetails = ExtractedDetails()
