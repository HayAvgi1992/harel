# Session Rules

These rules apply to every implementation session.

Each session focuses on **one story only** from `PLAN.md`.

---

# 1. Before Writing Code

1. Choose a single story from `PLAN.md`. Its status must be **Ready**: tasks, acceptance criteria and tests are defined, and it has no open questions.
2. Clearly state:
   - **In scope**
   - **Out of scope**
3. Read:
   - `ASSIGNMENT.md` (re-check the requirements)
   - `PLAN.md`
   - `DECISIONS.md`
   - The schema file, if the story touches the database
4. If the story needs a decision that isn't in `DECISIONS.md` yet, stop. Discuss the options and trade-offs, record the decision, and only then build.
5. Don't implement future stories or unrelated refactors.

---

# 2. Architecture Invariants

These rules are locked. If one has to change, update `DECISIONS.md` first.

| Rule | Description |
|------|-------------|
| Code decides, not the LLM (§3) | The APPROVE / MANUAL_REVIEW status is computed only by deterministic rules in code. |
| LLM extracts only (§3) | LLM output must match a strict schema and is validated before any rule uses it. |
| LLM can't change the status (§3) | If the LLM writes the `reason`, it receives the decision as input and its output never changes `status`. |
| Derived values are computed in code (§3) | E.g. `coagulation_status` and age are calculated from extracted values, not asked of the LLM. |
| Single core entry point (§2) | All logic sits behind `review_case(documents) -> result`. The CLI only parses arguments, calls it and writes output. |
| LLM gets text, never files (§4) | Only extracted (and filtered) text is sent to the LLM. PDF files are never uploaded. |
| Partial results, not crashes (§4) | An unreadable document never aborts the review. Missing fields are `null`; a missing decision-required field → `MANUAL_REVIEW` naming the document and field; otherwise a non-critical gap. |
| LLM never sees patient identifiers (§9) | Name, DOB, MRN and case number are read by code from headers. All patient mentions are replaced with placeholders, and Medicare ID, address and phones are deleted before any LLM call. |
| No fallback to the LLM for identity (§9) | If identity can't be read, the fields are `null` and the case goes to `MANUAL_REVIEW`. Identifiers are never sent to the LLM to "help". |
| Identity mismatch is material (§9) | Name, DOB or MRN differing across documents → `MANUAL_REVIEW`. |
| Every extracted value is verified (§5) | Each value carries a quote and document/page. Code checks the quote exists in the sent text; otherwise the value is discarded as missing. |
| One LLM call per document (§5) | Never merge documents into one extraction call. Cross-document comparison happens in code. |
| Retry once, then fail safe (§5) | A failed or truncated LLM response is retried once; after that its fields are missing → `MANUAL_REVIEW`. |
| No clinical judgment by the LLM (§6) | The LLM extracts facts and quotes only. Plausibility and clinical fit are code rules over verified data. |
| Clinical rules live in config (§6) | The Lung-RADS suspicious set (with its ACR source) and the expected-tests mapping are config, in one place, not hard-coded in rule logic. |
| Doubt goes to a human (§6) | A failed, unclear or missing check → `MANUAL_REVIEW`, naming what failed. There is no denial path. |
| Required output keys are untouched (§7) | Required keys exactly as specified. Additions go only in `non_critical_gaps`, `checks` and `extracted_details`, after them. |
| `reason` and `finding` come from code (§7) | Both are built from templates over checks and extracted values. No LLM call writes them. |
| No real-document data in the repo (§8) | Tests use fictional data only. The only committed content derived from real documents is the required sample output in `output/`. |
| Document type from a fixed list (§10) | The LLM classifies each document against the config list with a verified title quote. Unknown or unverified → `MANUAL_REVIEW`. |
| Keep layers clean | CLI → `review_case` → ingestion / extraction / rules. |

---

# 3. General Development Principles

- Implement the smallest solution that satisfies the current story.
- Don't introduce abstractions for future features.
- Match the existing project style.
- Prefer readability over clever code.
- Follow the code conventions in `CLAUDE.md`.

---

# 4. Security Rules

Always:

- Validate every external input (body, query, headers, files).
- Reject unknown or unexpected fields and types.
- Never execute or `eval` user-provided data.
- Return and store sanitized error messages.
- Keep secrets out of code and out of git.
- Never send patient identifiers to the LLM (DECISIONS §9). The leak test must stay green.
- Never log raw document text or patient identifiers.
- Keep case data in memory only. Don't write it to disk except the requested output file.
- Never commit the sample PDFs, text extracted from them, or recorded LLM answers about them.

---

# 5. Testing Rules

Every completed story must include tests.

- Test behavior, not implementation.
- Keep tests isolated (no shared state, no dependence on order).
- Cover at least:
  - Happy path
  - One failure path
- Run the full suite before closing the session.

---

# 6. Documentation Updates

| File | Update When |
|------|-------------|
| PLAN.md | A story is completed (tick its tasks and acceptance criteria, set status) |
| DECISIONS.md | A decision is made or changed |
| README.md | Usage or behavior changes |
| AI_USAGE.md | AI contributed something, or we corrected an AI suggestion |
| CLAUDE.md | The stack, commands or conventions change |
| Schema file | The database schema changes |

---

# 7. Session Exit Checklist

- [ ] Story completed
- [ ] Acceptance criteria satisfied
- [ ] Tests passing
- [ ] Architecture invariants preserved
- [ ] Documentation updated
- [ ] No unrelated refactors
- [ ] No secrets committed

---

# 8. Things Never To Do

- Don't commit unless explicitly asked.
- Don't push unless explicitly asked.
- Don't implement future stories.
- Don't make an architectural choice silently. It goes in `DECISIONS.md`.
- Don't accept AI design suggestions without checking them against `DECISIONS.md`.

---

# 9. Philosophy

The project intentionally favors:

- Meeting every stated requirement fully over adding extras.
- Correctness and clarity over cleverness.
- Explicit, explainable trade-offs.
- A setup the reviewer can run in one command.

When in doubt, choose the simplest design that satisfies the assignment and can be defended in the interview.
