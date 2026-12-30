# Assignment

Our own summary of the Harel Insurance home assignment. This is the source of truth for requirements. Interpretations and assumptions go in PLAN.md → Assumptions, not here.

---

## Goal

Build an **AI-based solution** that receives the medical documents of a **prior-authorization request** and returns a **reasoned recommendation** on that request.

The sample case is a request for pre-approval of a **Robotic-Assisted Transbronchial Lung Biopsy**.

## Input

One case made up of 5 medical documents (PDF):

1. Prior authorization request form: requested service, CPT codes, diagnoses, requested date
2. Clinical notes (history and physical / consultation)
3. CT chest report
4. Laboratory results
5. Pulmonary function tests

Together, the documents explain why the procedure is needed and whether the medical findings support it.

## What the solution must do

1. Process **all** documents in the case.
2. **Extract** the information relevant to reviewing the request.
3. **Summarize** the key medical findings.
4. **Evaluate** the request using simple decision logic (below).
5. **Return** a recommendation with an explanation.

## Information to extract

### Request details
- Patient details
- Requesting physician
- Requested procedure
- CPT codes
- Diagnoses
- Date of service
- Facility where the procedure will be performed

### Medical information
- Nodule location and size
- Nodule characteristics
- Lung-RADS category
- Documented PET-CT result
- Malignancy risk assessment
- FEV1 and DLCO
- Lab and coagulation status
- Reason for choosing the requested procedure

## Decision logic

### `APPROVE` when all of these hold
- There is a suspicious nodule that requires workup.
- There is a medical recommendation for tissue sampling.
- The requested procedure matches the findings and the patient's condition.
- Pre-procedure tests show no clear contraindication.

### `MANUAL_REVIEW` when any of these hold
- The information is insufficient to decide.
- There is a material inconsistency between documents.
- The findings cannot be clearly linked to the requested procedure.

A complex denial scenario is **not** required.

## Expected result for the sample case

**Status:** `APPROVE`

**Rationale (as given in the assignment):** The documents describe a suspicious right upper lobe nodule, Lung-RADS 4B, with a recommendation for tissue sampling. They also explain that the robotic approach suits the lesion's location and lowers risk compared with the transthoracic alternative, given the patient's COPD.

## Required output shape

```json
{
  "case_id": "string",
  "patient": {
    "name": "string",
    "date_of_birth": "YYYY-MM-DD",
    "mrn": "string"
  },
  "request": {
    "procedure": "string",
    "cpt_codes": ["string"],
    "requested_date": "YYYY-MM-DD"
  },
  "clinical_summary": {
    "finding": "string",
    "nodule_size": "string",
    "lung_rads": "string",
    "suv_max": "number",
    "fev1_percent": "number",
    "dlco_percent": "number",
    "coagulation_status": "string"
  },
  "recommendation": {
    "status": "APPROVE | MANUAL_REVIEW",
    "reason": "string"
  }
}
```

Expected values for the sample case:

| Field | Expected |
|---|---|
| `case_id` | `PA-2025-847291` |
| `patient.name` | `Margaret A. Johnson` |
| `patient.date_of_birth` | `1952-03-15` |
| `patient.mrn` | `847291` |
| `request.procedure` | Robotic-Assisted Transbronchial Lung Biopsy |
| `request.cpt_codes` | `31629`, `31632`, `77012` |
| `request.requested_date` | `2025-12-10` |
| `clinical_summary.finding` | Suspicious right upper lobe pulmonary nodule |
| `clinical_summary.nodule_size` | `18 x 15 mm` |
| `clinical_summary.lung_rads` | `4B` |
| `clinical_summary.suv_max` | `4.2` |
| `clinical_summary.fev1_percent` | `62` |
| `clinical_summary.dlco_percent` | `58` |
| `clinical_summary.coagulation_status` | `Normal` |
| `recommendation.status` | `APPROVE` |

## Deliverables

1. Source code
2. Short run instructions
3. The full output for the sample case
4. A short explanation of how the recommendation is reached
5. Known limitations, and what we would improve with more time
