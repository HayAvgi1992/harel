# Implementation Plan

Phased build plan: must-haves first, then should-haves, then nice-to-haves.

**Stack:** _TBD (see [DECISIONS.md §1](./DECISIONS.md))_

**Requirements:** [ASSIGNMENT.md](./ASSIGNMENT.md) · **Design reference:** [DECISIONS.md](./DECISIONS.md)

**Session rules:** [SESSION_RULES.md](./SESSION_RULES.md). Follow them for every story.

---

## Planning Gate

No code until every box below is checked.

- [x] Assignment requirements summarized in `ASSIGNMENT.md`
- [x] Requirements are broken down into must / should / nice (see Requirements Breakdown)
- [ ] Assumptions are listed and agreed on
- [x] Tech stack decision accepted (DECISIONS.md §1, §4, §5)
- [x] Core architecture decisions accepted (DECISIONS §1–§9)
- [ ] Code structure and module boundaries defined
- [ ] All Phase 0–2 stories are **Ready**
- [x] Interface contract drafted (CLI Contract, draft)
- [ ] Open questions are empty or explicitly parked

**Story status values:** `Draft` → `Ready` → `In progress` → `Done`

---

## Requirements Breakdown

Every line of the assignment maps to a row here. Every row maps to a story.

| # | Requirement (from ASSIGNMENT.md) | Priority | Story |
|---|---|---|---|
| R1 | Process **all** documents in a case (5 PDFs) | Must | TBD |
| R2 | Extract request details: patient, requesting physician, procedure, CPT codes, diagnoses, date of service, facility | Must | TBD |
| R3 | Extract medical info: nodule location and size, nodule characteristics, Lung-RADS, PET-CT result, malignancy risk, FEV1 / DLCO, lab and coagulation status, reason for choosing the procedure | Must | TBD |
| R4 | Summarize the key medical findings | Must | TBD |
| R5 | `APPROVE` logic: suspicious nodule + tissue-sampling recommendation + procedure matches findings and patient + no clear contraindication | Must | TBD |
| R6 | `MANUAL_REVIEW` logic: insufficient info, material inconsistency between documents, or findings can't be linked to the procedure | Must | TBD |
| R7 | Return a recommendation with a reason in the required JSON shape | Must | TBD |
| R8 | The sample case produces `APPROVE` and the expected values | Must | TBD |
| D1 | Deliverable: source code | Must | Phase 0–2 |
| D2 | Deliverable: short run instructions | Must | 5.1 |
| D3 | Deliverable: the full output for the sample case, committed | Must | TBD |
| D4 | Deliverable: short explanation of how the recommendation is reached | Must | 5.1 |
| D5 | Deliverable: known limitations and improvements with more time | Must | 5.1 |

## Assumptions

Gaps in the assignment that we fill ourselves. Each one is also listed in the README. **Status: proposed, not yet agreed.**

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
- [ ] Deadline and submission format (repo link? demo?)
- [x] **Ask the Harel contact about our assumptions?** No. We don't ask now; our assumptions go in the submission email, in one line (Story 5.6).

---

## Code Structure

_TBD after DECISIONS.md §1. Create folders and files as you reach each story; don't scaffold everything upfront._

```
harel/
├── CLAUDE.md
├── ASSIGNMENT.md
├── README.md
├── PLAN.md
├── DECISIONS.md
├── SESSION_RULES.md
├── AI_USAGE.md
├── INTERVIEW_PREP.md
├── .env.example
├── .gitignore
│
├── app/                      # TBD
└── tests/                    # TBD
```

### Module boundaries

| Module | Owns | Must not |
|--------|------|----------|
| TBD | | |

---

## Phases Overview

| Phase | Focus | Delivers |
|-------|-------|----------|
| **0** | Project skeleton | Runnable empty app, config, one-command start |
| **1** | Core pipeline (happy path) | The main flow of the assignment working end-to-end |
| **2** | Must-have features + tests | Every explicit requirement, with tests |
| **3** | Should-haves | Validation hardening, logging, health, error handling |
| **4** | Nice-to-haves | Extras that show depth, only if time allows |
| **5** | Submission polish | README, DECISIONS, AI_USAGE, INTERVIEW_PREP |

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

### Story 0.1: Dependencies and configuration

Status: Draft · Depends on: DECISIONS §1

**As a** developer
**I want** pinned dependencies and env-based config
**So that** every environment runs with the same settings

**Tasks**
- [ ] Dependency manifest with pinned versions
- [ ] Config module that loads settings from environment variables
- [ ] `.env.example` and `.gitignore`

**Acceptance criteria**
- [ ] The app loads its settings from the environment
- [ ] The defaults work for the local setup with no edits

---

### Story 0.2: One-command local run

Status: Draft · Depends on: DECISIONS §1, §2

**As a** reviewer
**I want** to install and run the tool with `pip install` plus one command
**So that** I can review a case without manual setup

**Tasks**
- [ ] Package entry point (`python -m <pkg> <case_dir>`)
- [ ] CLI that calls `review_case` (a stub at this stage) and prints JSON
- [ ] Clear error and non-zero exit code for a missing folder or missing API key

**Acceptance criteria**
- [ ] A fresh clone + venv + `pip install` + the documented command runs end-to-end (stub output)
- [ ] Bad input gives a clear message, not a stack trace

---

### Story 0.3: Test harness

Status: Draft · Depends on: Story 0.1

**As a** developer
**I want** a working test setup from day one
**So that** every story can ship with tests

**Tasks**
- [ ] Test runner config and shared fixtures
- [ ] One smoke test (app boots / health responds)

**Acceptance criteria**
- [ ] The full test suite runs with one command

---

## Phase 1 — Core Pipeline (Happy Path)

_Stories are derived from the Requirements Breakdown once the assignment is known._

## Phase 2 — Must-Have Features + Tests

_TBD_

## Phase 3 — Should-Haves

_TBD. Likely candidates: structured logging, health endpoint, consistent error model, input validation hardening._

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
- [ ] Assumptions and known limitations

### Story 5.2: DECISIONS.md
- [ ] Every decision lists its trade-off honestly

### Story 5.3: AI_USAGE.md
- [ ] Tools used, what helped, what AI got wrong

### Story 5.4: INTERVIEW_PREP.md
- [ ] Pitch, architecture, likely questions, trade-offs

### Story 5.5: Clean-clone check
- [ ] Clone into a fresh directory and follow only the README; it must work

### Story 5.6: Submission email
- [ ] Repo link and how to run it
- [ ] One line summarizing our key assumptions (see Assumptions)
- [ ] State clearly: the required output shape is returned exactly as specified, plus sections added on purpose (`non_critical_gaps`, `checks` with citations, `extracted_details`). Nothing required was changed or removed.

---

## Recommended Build Order

```
0.1 → 0.2 → 0.3 → 1.x → 2.x → 3.x (any order) → 4.x (if time) → 5.x
```

**First milestone (demo-able):** end of Phase 1, when the main flow works end-to-end.

**Must-have complete:** end of Phase 2, when all requirements are covered and tests are green.

---

## CLI Contract (Reference)

_Draft. Finalized in Story 0.2._

| Item | Contract |
|------|----------|
| Command | `python -m <pkg> <case_dir> [--output <file>]` |
| Input | A folder with the case's PDF documents |
| Output | The result JSON (see ASSIGNMENT.md) to stdout, or to `--output` |
| Exit code | `0` on a completed review (APPROVE or MANUAL_REVIEW), non-zero on errors (bad input, LLM failure) |
| Config | Anthropic credentials, model name and effort from environment variables (`.env.example`) |

---

## Definition of Done (Must-Have)

- [ ] All Phase 0–2 stories done
- [ ] Every Must requirement in the Requirements Breakdown maps to a passing test
- [ ] The app starts with one documented command
- [ ] The test suite passes with one command
- [ ] DECISIONS.md covers every significant choice
- [ ] README drafted (finalized in Phase 5)
