# Implementation Plan

Phased build plan: must-haves first, then should-haves, then nice-to-haves.

**Stack:** Python 3.11+ · pdfplumber · Anthropic Claude (official SDK) · Pydantic · pytest · ruff. CLI only, no storage (DECISIONS §1, §2, §4, §5, §8)

**Requirements:** [ASSIGNMENT.md](./ASSIGNMENT.md) · **Design reference:** [DECISIONS.md](./DECISIONS.md)

**Session rules:** [SESSION_RULES.md](./SESSION_RULES.md). Follow them for every story.

---

## Planning Gate

No code until every box below is checked.

- [x] Assignment requirements summarized in `ASSIGNMENT.md`
- [x] Requirements are broken down into must / should / nice (see Requirements Breakdown)
- [x] Assumptions are listed and agreed on
- [x] Tech stack decision accepted (DECISIONS.md §1, §4, §5)
- [x] Core architecture decisions accepted (DECISIONS §1–§10)
- [x] Code structure and module boundaries defined
- [x] All Phase 0–2 stories are **Ready**
- [x] Interface contract drafted (CLI Contract, draft)
- [x] Open questions are empty or explicitly parked

**Story status values:** `Draft` → `Ready` → `In progress` → `Done`

---

## Requirements Breakdown

Every line of the assignment maps to a row here. Every row maps to a story.

| # | Requirement (from ASSIGNMENT.md) | Priority | Story |
|---|---|---|---|
| R1 | Process **all** documents in a case (5 PDFs) | Must | 1.2, 1.4, 1.9 |
| R2 | Extract request details: patient, requesting physician, procedure, CPT codes, diagnoses, date of service, facility | Must | 1.1, 1.3, 1.4 |
| R3 | Extract medical info: nodule location and size, nodule characteristics, Lung-RADS, PET-CT result, malignancy risk, FEV1 / DLCO, lab and coagulation status, reason for choosing the procedure | Must | 1.1, 1.4, 1.5 |
| R4 | Summarize the key medical findings | Must | 1.8 |
| R5 | `APPROVE` logic: suspicious nodule + tissue-sampling recommendation + procedure matches findings and patient + no clear contraindication | Must | 1.7 |
| R6 | `MANUAL_REVIEW` logic: insufficient info, material inconsistency between documents, or findings can't be linked to the procedure | Must | 1.6, 1.7, 2.1 |
| R7 | Return a recommendation with a reason in the required JSON shape | Must | 1.1, 1.8 |
| R8 | The sample case produces `APPROVE` and the expected values | Must | 1.9, 2.2, 2.3 |
| D1 | Deliverable: source code | Must | Phase 0–2 |
| D2 | Deliverable: short run instructions | Must | 5.1 |
| D3 | Deliverable: the full output for the sample case, committed | Must | 2.3 |
| D4 | Deliverable: short explanation of how the recommendation is reached | Must | 5.1 |
| D5 | Deliverable: known limitations and improvements with more time | Must | 5.1 |

## Assumptions

Gaps in the assignment that we fill ourselves. Each one is also listed in the README. **Status: A1–A9 agreed; A10 added with DECISIONS §10.**

| # | Assumption | Why |
|---|---|---|
| A1 | Input documents are readable, text-based PDFs that are easy to extract. Scanned or layout-heavy documents are a known limitation (OCR or native PDF input are future improvements). | All sample PDFs have an extractable text layer (DECISIONS §4). |
| A2 | One case = one folder of PDFs. The system identifies each document's type from its content, not its filename. | Filenames from real senders aren't reliable. |
| A3 | Output is in English. | The expected output and all source documents are in English. |
| A4 | "Simple logic" means explicit, explainable rules that a reviewer can read in code. | The assignment says "simple logic" and asks for an explanation of how the recommendation is reached. |
| A5 | The `reason` text is judged on meaning, not exact wording. | The assignment itself gives two different wordings for the same case. |
| A6 | A wrong `APPROVE` is worse than an unnecessary `MANUAL_REVIEW`. When in doubt, the system routes to manual review. | Insurance setting: a human review is cheap; approving the wrong thing isn't. |
| A7 | Documents carry labeled header lines with the patient's identity (`Patient` / `Name`, `DOB` / `Date of Birth`, `MRN` / `Medical Record`), as in the sample case. | Code reads identity from headers so the LLM never sees it (DECISIONS §9). |
| A8 | A Lung-RADS category of 4A, 4B or 4X (category 4 and above) means a suspicious nodule. The set is kept in config. | Source: the ACR Lung-RADS reporting standard. The documents give a value but don't define the scale (DECISIONS §6). |
| A9 | Coagulation and lung function are judged by each report's own reference ranges and conclusion, not by fixed clinical cut-offs. | Avoids inventing clinical thresholds (DECISIONS §6). |
| A10 | Every case document is one of a fixed list of types (prior authorization request form, clinical notes, CT report, PET-CT report, laboratory results, pulmonary function test report). The list lives in config so it's easy to extend. Known types are separate from required tests: PET-CT is known, not required. | The C4 mapping and the cross-document checks need to know which document is which (DECISIONS §10). |

## Open Questions

- [x] **Output shape: exact or superset?** Required keys exactly, plus `non_critical_gaps`, `checks` and `extracted_details`. → DECISIONS §7
- [x] **Which document conflicts are "material"?** The sample case has minor conflicts but is expected to come out `APPROVE`, so some conflicts must become non-critical gaps, not manual review. Observed in the sample:
  - Age is "72-year-old" in the form and notes, but 73 by date of birth (and in the PFT report)
  - CPT 31632 ("each additional lobe") is requested, but only one lobe (RUL) is targeted
  - The form lists a PET-CT report as attached, but no PET-CT document is in the case. Its result is only quoted in the form and notes
  - The form mentions a screening chest X-ray on 10/01; the notes and CT report describe the CT itself as the screening exam
  → DECISIONS §6
- [x] **How does a reviewer run it without our API key?** Live runs need their own Anthropic credentials. Tests run without credentials (fake LLM, fictional data), and the sample output is committed. → DECISIONS §7, §8
- [x] **Which fields are "required for the decision"?** → DECISIONS §6
- [x] **Nullable output fields:** missing values are `null`. → DECISIONS §7
- [x] **Deadline and submission format:** a link to the public GitHub repo, sent to the reviewers (Story 5.6). No strict deadline.
- [x] **Ask the Harel contact about our assumptions?** No. We don't ask now; our assumptions go in the submission email, in one line (Story 5.6).

---

## Code Structure

**Status: Approved.** Every module traces to an accepted decision. Create files as you reach each story; don't scaffold everything upfront.

```
harel/
├── pyproject.toml              # Dependencies, package entry, ruff + pytest config (§1, §8)
├── .env.example                # Anthropic credentials, model name, effort (§5)
├── .gitignore
├── output/
│   └── PA-2025-847291.json     # Sample case output, deliverable D3 (§7)
│
├── priorauth/
│   ├── __main__.py             # CLI: `python -m priorauth <case_dir> [--output FILE]` (§2)
│   ├── service.py              # review_case(documents) -> result: runs the pipeline in order (§2)
│   ├── config.py               # Every fixed value: limits, messages, prompt, labels, defaults; one class per module (§11)
│   ├── settings.py             # Reads env vars: model, effort (§5)
│   ├── clinical_rules.toml     # Lung-RADS suspicious set + source; expected-tests mapping; document types (§6, §10)
│   ├── clinical_rules.py       # Loads and validates clinical_rules.toml at startup (§6, §10)
│   ├── schemas.py              # Pydantic models: extracted facts with citations, output contract (§3, §5, §7)
│   ├── ingestion.py            # PDF → text per page with page numbers; records unreadable docs (§4)
│   ├── identity.py             # Reads identifiers from headers; redacts text before the LLM (§9)
│   ├── extraction.py           # One LLM call per document, in parallel; retry once; quote verification (§5)
│   ├── consistency.py          # Cross-document comparison: material inconsistency vs non-critical gap (§6)
│   ├── decision.py             # Derived values; C1–C4; decision-required fields; final status (§3, §6)
│   └── report.py               # Builds output JSON; `reason` and `finding` templates (§7)
│
└── tests/
    ├── fixtures/               # Fictional documents and fake LLM answers (§8)
    ├── pdf_builder.py          # Builds fictional PDFs at test time (§8)
    ├── fake_llm.py             # Fake LLM client returning prepared answers (§8)
    └── test_*.py               # One test file per module + pipeline + failure paths (§8)
```

**Pipeline order inside `review_case`:**

```
ingestion → identity (read + redact) → extraction (per document, parallel, verified)
          → consistency → decision → report
```

### Module boundaries

| Module | Owns | Must not |
|--------|------|----------|
| `__main__` | Parse args, call `review_case`, write JSON, exit codes, clear error messages | Contain any review logic |
| `service` | Run the pipeline steps in order and pass results between them | Make decisions, call pdfplumber or the LLM directly |
| `config` | Every fixed value of the app, in one class per module | Contain logic; hold clinical rules or secrets |
| `settings` | Read env vars (model, effort) with defaults | Hold clinical rules |
| `clinical_rules.toml` | The Lung-RADS suspicious set with its ACR source; the biopsy CPT codes and lesion-location terms; the expected-tests mapping (test → source document → what "OK" means); the fixed list of document types | Hold code or secrets |
| `clinical_rules` | Load the TOML and reject an invalid config with a clear message | Apply the rules; hold rule values |
| `schemas` | Pydantic models: per-document extracted facts (each value with quote, document, page; all nullable); the output contract | Contain logic beyond validation |
| `ingestion` | Read PDFs with pdfplumber, page by page; mark unreadable documents | Call the LLM; interpret content |
| `identity` | Read name, DOB, MRN and case number from labeled headers; replace patient mentions with placeholders; delete Medicare ID, address, phones | Ever pass identifiers to the LLM; guess identity from free text |
| `extraction` | Build the prompt, call Claude once per document in parallel, classify the document type against the config list (with a verified title quote), validate against the schema, retry once, discard values whose quote isn't in the sent text | Judge clinical plausibility; see unredacted text; merge documents into one call |
| `consistency` | Compare structured fields across documents; classify each difference as material or a non-critical gap | Decide the status |
| `decision` | Derive `coagulation_status`; evaluate C1–C4 from the config; check decision-required fields; set `APPROVE` / `MANUAL_REVIEW` | Call the LLM; hard-code clinical thresholds |
| `report` | Assemble required keys exactly as specified, then `non_critical_gaps`, `checks`, `extracted_details`; fill the `reason` and `finding` templates | Change the status; call the LLM |

**Why TOML for the clinical rules:** Python reads it with the standard library (`tomllib`), so no extra dependency, and it keeps rules as data, separate from code. Adding a test of an existing kind (e.g. another lab panel judged by reference ranges) is a config change. A new *kind* of check needs code.

**Logging:** standard `logging` in every module, no logging module of our own. Each stage logs **start**, each **attempt**, and **stop with its reason**, so a failure shows where it fell: ingestion, identity, extraction, consistency, decision or report. **Never log document text or patient identifiers** (§9).

**Not included on purpose:** no API layer, database, cache or Docker (§2); no separate prompts folder (the one prompt lives in `config.py`).

### Open questions for this structure

- [x] **How is each document's type identified?** The LLM classifies it against the fixed list in config, with a verified title quote. → DECISIONS §10
- [x] **Package name:** `priorauth`.

---

## Phases Overview

| Phase | Focus | Delivers |
|-------|-------|----------|
| **0** | Project skeleton | Runnable empty app, config, one-command start |
| **1** | Pipeline stages | Each stage built and tested alone, in structure order, then wired together |
| **2** | Must-have completion | Failure paths, opt-in live test, committed sample output |
| **3** | Should-haves | TBD |
| **4** | Nice-to-haves | Extras that show depth, only if time allows |
| **5** | Submission polish | README, DECISIONS, AI_USAGE, submission email |

---

## Story Template

```
### Story X.Y: <Title>

Status: Draft
Requirement(s): R#
Depends on: Story X.Y, DECISIONS §N

**As a** <role>
**I want** <capability>
**So that** <value>

**Design notes**
- Approach / data model / endpoint shape

**Trade-offs**
- Chose A over B because …

**Tasks**
- [ ] …

**Acceptance criteria**
- [ ] …

**Tests**
- [ ] Happy path: …
- [ ] Failure path: …

**Open questions**
- ?
```

---

## Phase 0 — Project Skeleton

### Story 0.1: Project setup and settings

Status: Done · Requirement: D1 · Depends on: DECISIONS §1, §5, §8

**As a** developer **I want** an installable package with pinned dependencies, settings from env vars and a working test/lint setup **so that** every later story starts from a clean, runnable base.

**Tasks**
- [x] `pyproject.toml`: runtime deps (`anthropic`, `pdfplumber`, `pydantic`), dev deps (`pytest`, `ruff`), ruff and pytest config
- [x] `.env.example` with the Anthropic credentials, model name (default `claude-opus-5-6`) and effort
- [x] Add Python entries to `.gitignore` (`.venv/`, `__pycache__/`, caches)
- [x] `priorauth/settings.py`: reads model and effort from env, with defaults
- [x] Load `.env` automatically (python-dotenv); shell variables take precedence (DECISIONS §5)
- [x] Empty `priorauth/__init__.py`, `tests/` folder

**Acceptance criteria**
- [x] Fresh venv + `pip install -e ".[dev]"` succeeds
- [x] `pytest` and `ruff check` both run green with one command each
- [x] Settings use defaults when env vars are unset and env values when set

**Tests**
- [x] Happy path: defaults load
- [x] Failure path: an invalid effort value is rejected with a clear error

---

### Story 0.2: CLI and `review_case` stub

Status: Done · Requirement: D1, D2 · Depends on: Story 0.1, DECISIONS §2

**As a** reviewer **I want** `python -m priorauth <case_dir> [--output FILE]` to run end-to-end on a stub **so that** the entry point and error handling are settled before any logic exists.

**Tasks**
- [x] `priorauth/__main__.py`: parse args; validate the folder exists and has at least one `.pdf`; call `review_case`; print JSON or write `--output`
- [x] `priorauth/service.py`: `review_case(documents) -> result` stub returning a fixed placeholder result
- [x] Logging setup (standard `logging`), start/stop log lines for the run
- [x] Exit codes per the CLI Contract

**Acceptance criteria**
- [x] Valid folder → stub JSON on stdout, exit `0`
- [x] `--output FILE` writes the file instead
- [x] Missing folder or no PDFs → one clear message, no stack trace, non-zero exit

**Tests**
- [x] Happy path: stub JSON printed for a folder with a PDF
- [x] Failure path: missing folder → non-zero exit and a clear message

---

## Phase 1 — Pipeline Stages (Structure Order)

Each story builds one stage and tests it alone with fictional data. Story 1.9 wires them together.

### Story 1.1: Schemas and clinical rules config

Status: Done · Requirement: R2, R3, R7 · Depends on: Story 0.1, DECISIONS §5, §6, §7, §10

**As a** developer **I want** the data models and the clinical rules config defined first **so that** every stage speaks the same types and no rule is hard-coded.

**Tasks**
- [x] `schemas.py`: `Citation` (document, page, quote) for the output; a cited value type (value + quote + page) for the LLM's answer, with the document added by code; `DocumentFacts` (all R2/R3 fields + document type, all nullable); the output model (required keys exactly as in ASSIGNMENT.md, then `non_critical_gaps`, `checks`, `extracted_details`)
- [x] `clinical_rules.toml`:
  - Lung-RADS suspicious set `4A`, `4B`, `4X` with the ACR Lung-RADS source next to it
  - **Known document types** (6): prior authorization request form, clinical notes, CT report, PET-CT report, laboratory results, pulmonary function test report
  - **Required tests** (separate list): coagulation → laboratory results → within the lab's reference ranges; lung function → pulmonary function test report → the report's own conclusion
- [x] `clinical_rules.py`: loader that validates the config at startup

**Acceptance criteria**
- [x] The output model serializes the required keys first, exactly as specified, then the 3 extra sections
- [x] Known types and required tests are two separate lists; PET-CT is known but not required
- [x] An invalid config fails at startup with a clear message

**Tests**
- [x] Happy path: config loads; output model serializes in the right key order with `null` for missing values
- [x] Failure path: a required test pointing at an unknown document type is rejected

---

### Story 1.2: Ingestion

Status: Done · Requirement: R1 · Depends on: Story 1.1, DECISIONS §4

**As a** system **I want** every PDF read into text page by page, with unreadable files recorded instead of crashing **so that** later stages get all the text there is and know what's missing.

**Tasks**
- [x] `ingestion.py`: pdfplumber per page, keeping page numbers; file name kept as the document reference
- [x] A document with no text layer or a read error is marked unreadable with a reason, and the run continues
- [x] Logs: start, per-document result, stop (no text logged)
- [x] Add `reportlab` to dev deps; test helper that builds fictional PDFs at test time (no binary fixtures committed)

**Acceptance criteria**
- [x] A readable fictional PDF returns its text per page with correct page numbers
- [x] A broken or image-only PDF is marked unreadable; other documents still load

**Tests**
- [x] Happy path: fictional 2-page PDF → 2 pages of text
- [x] Failure path: corrupt file → marked unreadable, no exception

**Resolved questions**
- [x] Fixture PDFs are generated at test time with a dev-only writer (`reportlab`). No binary fixtures in the repo (DECISIONS §8).

---

### Story 1.3: Identity and redaction

Status: Done · Requirement: R2 · Depends on: Story 1.2, DECISIONS §9

**As a** system **I want** patient identity read from document headers and removed from the text **so that** the output has identity and the LLM never sees it.

**Tasks**
- [x] `identity.py`: read name, DOB, MRN and case number from labeled headers (label variants: `Patient`, `Beneficiary Name`, `Name`, `DOB`, `Date of Birth`, `MRN`, `Medical Record`, tracking / case number)
- [x] Normalize: name to display form, DOB to `YYYY-MM-DD`
- [x] Redact: every form of the name (full, "LAST, FIRST M.", "Mrs. Last"…) → `[PATIENT]`; DOB, MRN and case number → placeholders; delete Medicare ID, address and phone numbers
- [x] Per-document identity kept for the cross-document check (Story 1.6)

**Acceptance criteria**
- [x] Identity read correctly from fictional documents in the sample's header format
- [x] **Leak test:** the redacted text contains none of the identifiers in any of their forms
- [x] No labeled header → identity fields `null`; nothing falls back to the LLM, and the document's text is withheld (§9)

**Tests**
- [x] Happy path: identity extracted and normalized
- [x] Leak test (required, §9)
- [x] Failure path: unknown header format → `null` identity

---

### Story 1.4: Extraction with a fake LLM

Status: Done · Requirement: R1, R2, R3 · Depends on: Story 1.3, DECISIONS §3, §5, §10

**As a** system **I want** one structured LLM call per redacted document, in parallel, with one retry **so that** facts come back typed, with citations, and failures fail safe.

**Tasks**
- [x] `extraction.py`: the prompt (extract facts only, verbatim quotes, `null` when absent, classify the document type against the config list); Claude call with structured output into `DocumentFacts`
- [x] The LLM client is passed in, so tests use `tests/fake_llm.py`
- [x] Calls run in parallel for readable documents only
- [x] Retry once on a failed, truncated or schema-failed response; after that the document's facts are all missing and the failure is recorded
- [x] Logs: start, each attempt, stop with reason (no text or quotes logged)
- [x] One live API call with a fictional document, run by hand, to confirm early that the API accepts the `DocumentFacts` schema (`tests/test_live_extraction.py`, opt-in; passed 2027-01-02 with `claude-opus-5-6`)

**Acceptance criteria**
- [x] Fake LLM answers are parsed into `DocumentFacts`
- [x] A first failure followed by success → facts used
- [x] Two failures → all facts missing, failure recorded, no exception

**Tests**
- [x] Happy path: fictional document + fake answer → facts
- [x] Failure path: retry succeeds; retry fails

---

### Story 1.5: Quote verification

Status: Done · Requirement: R3 · Depends on: Story 1.4, DECISIONS §5, §10

**As a** system **I want** every extracted value checked against the text actually sent **so that** a made-up value can't reach the decision.

**Tasks**
- [x] Check each citation's quote exists on the cited page of the sent (redacted) text, with whitespace normalized
- [x] A number or code must also appear in its own quote (§5)
- [x] Unverified value → set to `null`, recorded as dropped
- [x] Unverified or unknown document type → document type unknown

**Acceptance criteria**
- [x] Verified values are kept unchanged
- [x] A quote not in the text, or on the wrong page, drops the value
- [x] A real quote with a wrong number or code drops the value

**Tests**
- [x] Happy path: all quotes verify
- [x] Failure path: invented quote → value dropped; invented title → type unknown

---

### Story 1.6: Cross-document consistency

Status: Done · Requirement: R6 · Depends on: Story 1.5, DECISIONS §6, §9

**As a** system **I want** the same fields compared across documents and each difference classified **so that** material inconsistencies and non-critical gaps are explicit.

**Tasks**
- [x] `consistency.py`, one rule per row of the §6 table:
  - Name, DOB or MRN differs → material
  - One document states two different patients → material
  - Nodule lobe, size (largest dimension) or Lung-RADS differs → material
  - Stated age off by 1 from the age computed from DOB, as of the requested date of service → gap `AGE_MISMATCH`; off by more than 1 → material; no date of service → age check skipped
  - CPT 31632 requested with a single target lobe → gap
  - A PET-CT result extracted but no PET-CT document in the case → gap (not detected from the form's checkboxes)
  - Document without facts (unreadable, withheld or failed extraction) → gap; whether a decision-required field is now missing is checked in Story 1.7
- [x] Each item: a code and a description, no patient identifiers in the text

**Acceptance criteria**
- [x] Each rule fires on its fictional trigger and stays silent otherwise
- [x] A fictional case shaped like the sample yields exactly the 3 expected gaps

**Tests**
- [x] One test per rule (trigger and no-trigger)

**Resolved questions**
- [x] Age reference date: the requested date of service. If it's missing, the age check is skipped.
- [x] "Report quoted but missing": a PET-CT result extracted with no PET-CT document present. The form's attachment checkboxes aren't used: they don't survive text extraction (§4).

---

### Story 1.7: Decision

Status: Done · Requirement: R5, R6 · Depends on: Story 1.6, DECISIONS §3, §6

**As a** system **I want** the status computed by code rules from verified data and config **so that** the decision is deterministic and explainable.

**Tasks**
- [x] `decision.py`: derived values (`coagulation_status` from values vs the lab's reference ranges; the age is computed in Story 1.6)
- [x] Add the lung biopsy CPT code (31629) to `clinical_rules.toml` and its loader, not hardcoded
- [x] Any requested CPT code outside the expected list in config → `MANUAL_REVIEW`
- [x] C1–C4 per §6, reading the Lung-RADS set, the biopsy CPT code and the required-tests mapping from config
- [x] Decision-required fields check (missing → `MANUAL_REVIEW` naming the field, and any document that wasn't reviewed or lost an unverified value)
- [x] Document of unknown type → `MANUAL_REVIEW` (§10)
- [x] Final status: `APPROVE` only if C1–C4 pass, nothing decision-required is missing and no material inconsistency
- [x] Each check's result kept with its citations, for the `checks` section

**Acceptance criteria**
- [x] Sample-shaped fictional facts → `APPROVE`, **without any PET-CT document**
- [x] Each failing criterion, each missing required test and each material inconsistency → `MANUAL_REVIEW` with its named reason

**Tests**
- [x] Happy path: `APPROVE`
- [x] Failure paths: one per criterion; missing coagulation; missing lung-function conclusion; Lung-RADS 3

---

### Story 1.8: Report

Status: Done · Requirement: R4, R7 · Depends on: Story 1.7, DECISIONS §7

**As a** reviewer **I want** the output JSON assembled exactly to the contract **so that** required keys are untouched and the extra sections explain the decision.

**Tasks**
- [x] `report.py`: fill the required keys from identity, facts and derived values
- [x] One value chosen per field when several documents state it (§7)
- [x] `finding` template from Lung-RADS + location
- [x] `reason` templates for `APPROVE` (supporting findings, incl. risk score) and `MANUAL_REVIEW` (every failed check and missing field)
- [x] `non_critical_gaps`, `checks` (with citations), `extracted_details`
- [x] A page with no text in an otherwise readable document → non-critical gap naming the document and page (§4)
- [x] A value dropped by quote verification (`dropped_fields`) that the decision doesn't need → non-critical gap naming the document and field, never the value (§5)
- [x] A missing fact the decision doesn't need, or an unknown case number → non-critical gap (§6)

**Acceptance criteria**
- [x] Required keys and types match ASSIGNMENT.md exactly
- [x] The `reason` can never contradict the status

**Tests**
- [x] Happy path: sample-shaped data → expected required values and key order
- [x] Textless page in a readable document → gap naming the document and page
- [x] Dropped value the decision doesn't need → gap naming the document and field
- [x] Failure path: `MANUAL_REVIEW` reason lists each failure

---

### Story 1.9: Wire the pipeline

Status: Ready · Requirement: R1–R8 · Depends on: Stories 1.2–1.8, DECISIONS §2

**As a** reviewer **I want** `review_case` and the CLI to run all stages in order **so that** one command reviews a whole case.

**Tasks**
- [ ] `service.py`: ingestion → identity → extraction → verification → consistency → decision → report
- [ ] Real Claude client used by the CLI, keeping the SDK's default connection retries (§5); the fake one by tests
- [ ] Missing credentials → a clear error message and non-zero exit, before any document is processed (the SDK alone raises a generic `TypeError`)
- [ ] Stage logs show where a failure fell

**Acceptance criteria**
- [ ] Pipeline test: a fictional sample-shaped case through `review_case` with the fake LLM → `APPROVE` with 3 non-critical gaps

**Tests**
- [ ] Happy path: the pipeline test above

---

## Phase 2 — Must-Have Completion

### Story 2.1: Failure-path tests

Status: Ready · Requirement: R6 · Depends on: Story 1.9, DECISIONS §8

**As a** reviewer **I want** every failure path proven through `review_case` **so that** doubt always ends in `MANUAL_REVIEW` with a clear reason.

**Tasks / tests**, each through `review_case` with the fake LLM, each ending in `MANUAL_REVIEW` with a reason naming what failed:
- [ ] Unreadable PDF holding a decision-required field
- [ ] Missing required test (no coagulation results)
- [ ] Extracted value whose quote isn't in the sent text
- [ ] LLM fails, and fails again on retry
- [ ] Unreadable identity, and identity mismatch between documents
- [ ] Unknown document type

---

### Story 2.2: Opt-in end-to-end test on the real case

Status: Ready · Requirement: R8 · Depends on: Story 1.9, DECISIONS §8

**As a** developer **I want** one live test on the real sample PDFs **so that** the fake answers haven't drifted from the real model.

**Tasks**
- [ ] Test reads the case folder path from an env var; skipped unless the path and credentials are set
- [ ] Assert every row of the expected-values table in ASSIGNMENT.md, plus `APPROVE`

**Acceptance criteria**
- [ ] Skipped in the default `pytest` run; passes when run live

---

### Story 2.3: Sample output (deliverable D3)

Status: Ready · Requirement: R8, D3 · Depends on: Story 2.2, DECISIONS §7

**As a** reviewer **I want** the full output for the sample case committed **so that** I can see the result without running anything.

**Tasks**
- [ ] Run the CLI live on the sample case and write `output/PA-2025-847291.json`
- [ ] Review it by hand: expected values, 3 non-critical gaps, no unexpected content

**Acceptance criteria**
- [ ] The file matches the expected-values table and is committed; it's the only committed content derived from the real documents

---

## Phase 3 — Should-Haves

_TBD._

## Phase 4 — Nice-to-Haves

### Story 4.x: Docker image

Status: Draft · Depends on: DECISIONS §2

- [ ] `Dockerfile` that runs the CLI against a mounted case folder, with the API key passed via env

_More TBD_

---

## Phase 5 — Submission Polish

### Story 5.1: README
- [ ] Output section: the required shape is returned exactly as specified, plus sections added on purpose (`non_critical_gaps`, `checks` with citations, `extracted_details`). Nothing required was changed or removed.
- [ ] How to run
- [ ] How to run tests
- [ ] Example requests / usage
- [ ] Brief architecture overview
- [ ] Assumptions and known limitations, incl. zero data retention not supported (§5)

### Story 5.2: DECISIONS.md
- [ ] Every decision lists its trade-off honestly

### Story 5.3: AI_USAGE.md
- [ ] Tools used, what helped, what AI got wrong

### Story 5.5: Clean-clone check
- [ ] Clone into a fresh directory and follow only the README; it must work

### Story 5.6: Submission email
- [ ] Repo link and how to run it
- [ ] One line summarizing our key assumptions (see Assumptions)
- [ ] State clearly: the required output shape is returned exactly as specified, plus sections added on purpose (`non_critical_gaps`, `checks` with citations, `extracted_details`). Nothing required was changed or removed.

---

## Recommended Build Order

```
0.1 → 0.2 → 1.1 → 1.2 → … → 1.9 → 2.1 → 2.2 → 2.3 → 3.x (any order) → 4.x (if time) → 5.x
```

**First milestone (demo-able):** end of Phase 1, when a fictional case runs end-to-end through the CLI with the fake LLM.

**Must-have complete:** end of Phase 2, when all requirements are covered and tests are green.

---

## CLI Contract (Reference)

_Final (Story 0.2)._

| Item | Contract |
|------|----------|
| Command | `python -m priorauth <case_dir> [--output <file>]` |
| Input | A folder with the case's PDF documents |
| Output | The result JSON (see ASSIGNMENT.md) to stdout, or to `--output`. Logs and errors go to stderr |
| Exit code | `0` on a completed review (`APPROVE` or `MANUAL_REVIEW`, including LLM failures, which fail safe to `MANUAL_REVIEW`); `2` on bad input (arguments, case folder, output path); `1` on an unexpected error |
| Config | Anthropic credentials, model name and effort from environment variables (`.env.example`) |

---

## Definition of Done (Must-Have)

- [ ] All Phase 0–2 stories done
- [ ] Every Must requirement in the Requirements Breakdown maps to a passing test
- [ ] The app starts with one documented command
- [ ] The test suite passes with one command
- [ ] DECISIONS.md covers every significant choice
- [ ] README drafted (finalized in Phase 5)
