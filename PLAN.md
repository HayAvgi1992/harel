# Implementation Plan

Phased build plan: must-haves first, then should-haves, then nice-to-haves.

**Stack:** _TBD (see [DECISIONS.md §1](./DECISIONS.md))_

**Requirements:** [ASSIGNMENT.md](./ASSIGNMENT.md) · **Design reference:** [DECISIONS.md](./DECISIONS.md)

**Session rules:** [SESSION_RULES.md](./SESSION_RULES.md). Follow them for every story.

---

## Planning Gate

No code until every box below is checked.

- [x] Assignment requirements summarized in `ASSIGNMENT.md`
- [ ] Requirements are broken down into must / should / nice (see Requirements Breakdown)
- [ ] Assumptions are listed and agreed on
- [ ] Tech stack decision accepted (DECISIONS.md §1)
- [ ] Core architecture decisions accepted
- [ ] Code structure and module boundaries defined
- [ ] All Phase 0–2 stories are **Ready**
- [ ] API contract (or interface contract) drafted
- [ ] Open questions are empty or explicitly parked

**Story status values:** `Draft` → `Ready` → `In progress` → `Done`

---

## Requirements Breakdown

Every line of the assignment maps to a row here. Every row maps to a story.

| # | Requirement (from ASSIGNMENT.md) | Priority | Story |
|---|---|---|---|
| R1 | TBD | Must / Should / Nice | |

## Assumptions

Gaps in the assignment that we fill ourselves. Each one is also listed in the README.

| # | Assumption | Why |
|---|---|---|
| A1 | TBD | |

## Open Questions

- [ ] What exactly does the assignment require? (waiting for the brief)
- [ ] Is there a required or preferred tech stack?
- [ ] What is the deadline, and how is it submitted (repo / zip / demo)?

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
├── docker-compose.yml        # if accepted in DECISIONS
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

Status: Draft · Depends on: DECISIONS §1

**As a** reviewer
**I want** to start everything with a single command
**So that** I can run the project without manual setup

**Tasks**
- [ ] `Dockerfile` / `docker-compose.yml` (or equivalent)
- [ ] Database init on first boot (if there's a DB)
- [ ] Healthchecks on dependencies

**Acceptance criteria**
- [ ] A fresh clone plus the documented command brings the app up
- [ ] The app responds on the documented port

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

_TBD_

---

## Phase 5 — Submission Polish

### Story 5.1: README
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

---

## Recommended Build Order

```
0.1 → 0.2 → 0.3 → 1.x → 2.x → 3.x (any order) → 4.x (if time) → 5.x
```

**First milestone (demo-able):** end of Phase 1, when the main flow works end-to-end.

**Must-have complete:** end of Phase 2, when all requirements are covered and tests are green.

---

## API Contract (Reference)

| Method | Path | Story | Notes |
|--------|------|-------|-------|
| TBD | | | |

---

## Definition of Done (Must-Have)

- [ ] All Phase 0–2 stories done
- [ ] Every Must requirement in the Requirements Breakdown maps to a passing test
- [ ] The app starts with one documented command
- [ ] The test suite passes with one command
- [ ] DECISIONS.md covers every significant choice
- [ ] README drafted (finalized in Phase 5)
