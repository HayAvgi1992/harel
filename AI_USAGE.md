# AI Tool Usage

_Fill this in during the project. Add entries as they happen, not from memory at the end._

## Tools I Used

- Claude Code (inside Cursor) as the planning and pair-programming assistant.

---

## Working Log

| Date | Story / Decision | What AI did | What I changed or rejected, and why |
|------|------------------|-------------|--------------------------------------|
| 2026-12-30 | Planning | Drafted a doc structure (CLAUDE.md and PLAN.md) | Changed: had it rebuilt on my previous project's template. I already work this way with coding agents; kept what works |
| 2026-12-30 | Requirements | Summarized the assignment and flagged cross-document inconsistencies in the sample case (age, CPT 31632, missing PET-CT report, CXR mention). Left the patient details out of the expected-values table | Changed: sample data only, and the required output includes these fields, so the table stays complete |
| 2026-12-30 | Decisions §1, §3, §5, §9 | Proposed options and trade-offs: Python, code decides instead of the LLM, Claude with one call per document and quote checks, identifiers removed before the LLM | Accepted. For §9 I added the trade-off we accept (privacy over format flexibility) and the rule that we never fall back to sending identifiers to the LLM |
| 2026-12-30 | Decision §2: interface | Proposed a CLI plus an optional API, and Docker as a should-have | Rejected the API: it isn't a deliverable, and it adds upload handling, size limits and validation. Moved Docker to nice-to-have: there's nothing to orchestrate |
| 2026-12-30 | Decision §4: unreadable documents | Proposed sending every case with an unreadable document to `MANUAL_REVIEW` | Changed: only if a decision-required field is missing. Otherwise decide normally and report the gap, with every field we could read still filled in |
| 2026-12-31 | Decision §6: lung function | Proposed a fixed cut-off of FEV1 ≥ 40% | Rejected: we shouldn't invent clinical thresholds. We use the report's own conclusion, with a verified quote |
| 2026-12-31 | Decision §6: procedure match | Proposed comparing the lobe in the request to the lobe in the CT report | Rejected: the request has no lobe field. We check for a lung biopsy CPT code and a quoted reason that refers to the lesion's location |
| 2026-12-31 | Decision §6: clinical rules | Proposed the Lung-RADS set and the pre-procedure checks as rules, without naming a source for the scale | Changed: the ACR source is named next to the set, and the expected tests are an explicit mapping. Both live in config, so they're easy to change and extend |
| 2026-12-31 | Decisions §7, §8 | Proposed the extra output sections, a template `reason`, and fictional test data | Accepted, with "warnings" renamed to "non-critical gaps". Also required the README and the submission email to say that nothing in the required output was changed |
| 2026-12-31 | Code structure, §10 | Drafted the modules and their boundaries; noticed that no decision covered how a document's type is identified | Accepted, and added logging per stage (start, attempt, stop with reason) so a failure shows where it fell. Clarified that known document types and required tests are two separate lists: PET-CT is known, not required |
| 2026-12-31 | Stories, Phases 0–2 | Drafted 14 stories with tasks, acceptance criteria and tests | Accepted, after settling the open questions: test PDFs are generated at test time, and age is checked against the requested date of service |
| 2026-12-31 | Story 0.1 | Wrote `pyproject.toml`, `.env.example`, `settings.py` and its tests; proposed `high` as the default effort | Approved after asking what model effort means; high is worth it for a medical decision with few calls |
| 2027-01-01 | Story 0.1 | Proposed no automatic `.env` loading, to avoid an extra dependency | Changed: added python-dotenv. One dependency is worth a frictionless run for the reviewer |
| 2027-01-01 | Story 0.2 | Wrote the CLI, the `review_case` stub and their tests; proposed exit codes `1` / `2`, logs on stderr, and a stub that returns `MANUAL_REVIEW` so an unfinished build can't approve | Reviewed and approved; stub returning `MANUAL_REVIEW` is the right fail-safe |
| 2027-01-01 | Story 1.1 | Wrote the schemas, `clinical_rules.toml`, its loader and their tests; checked the API docs and shaped the schema around the nullable-field limit; added a `clinical_rules.py` module that wasn't in the approved structure | Approved: separate `clinical_rules` module, document name added by code so filenames never reach the model, and every field required but nullable so nothing is skipped silently |
| 2027-01-02 | Story 1.2 | Wrote `ingestion.py`, the test PDF builder and their tests; checked how pdfplumber fails on corrupt, truncated and protected files first; proposed logging documents by position, because a file name could contain a patient's name | Approved: unreadable documents are marked with a reason instead of crashing, logs use document numbers not filenames, and a textless page becomes a non-critical gap so nothing is silently skipped |
| 2027-01-02 | Story 1.3 | Wrote `identity.py`, the leak test and the other tests; found in the samples that the MRN is embedded in report and accession numbers; proposed withholding a document's text when its own name or date of birth can't be read | Approved: a document that can't be redacted reliably is withheld from the LLM entirely, identifiers found in one document are removed from all, and all phones, emails and addresses are deleted since code can't tell whose they are |
| 2027-01-02 | Story 1.4 | Wrote `extraction.py` with the prompt, the fake LLM and the tests; ran the real SDK against a simulated server to see how each failure arrives; raised the option of switching models on a refusal and recommended against it | Approved: one call per redacted document in parallel, no automatic model switch on refusal, SDK connection retries kept, and the live schema check done early, which found the zero-retention model rejects our schema; recorded as a known limitation |
| 2027-01-02 | Decision §11: fixed values | Recommended keeping constants in the module that uses them | Changed: all fixed values are in one `config.py`, with a section per module, so someone new knows where to change an error text or a limit without searching the codebase |
| 2027-01-02 | Story 1.5 | Wrote the quote verification and its tests; rejected empty quotes, which would match any text; pointed out that a real quote could still carry a wrong value. A live check on `claude-opus-5-5` also showed that our docs wrongly recommended it: it rejects our schema as too large | Approved quote verification, and added that numbers and codes must appear in their quote, since a real quote with a wrong value could still reach the decision |
| 2027-01-02 | Story 1.6 | Wrote `consistency.py` and its tests; noticed two cases the plan didn't cover (a stated age off by more than 1, and one document naming two patients) and proposed treating both as material | Approved: age off by more than 1 and a document naming two patients are material, not just gaps, and a dropped unverified value will be reported as a non-critical gap so nulls are explained. |
| 2027-01-02 | Story 1.7 | Wrote `decision.py` and its tests; filled three details the rules left open: a list of location words proves that the reason refers to the lesion's location, only the request form says what is requested, and one document advising against tissue sampling is enough for manual review. Pointed out that an unrelated CPT code on the form could be approved along with the biopsy, and proposed a list of expected codes | Approved the cautious options: location word required in the procedure rationale quote, CPT codes count only from the request form, conflicting sampling recommendations go to manual review, and any unexpected CPT code blocks approval. |
| 2027-01-02 | Story 1.8 | Wrote `report.py` and its tests; proposed how to choose between documents that state the same fact (the document that is the authority on it), and leaving patient fields `null` when documents disagree | Approved: output values come from the authoritative document, a disputed patient field is null rather than picking one, the rationale is the verified quote word for word, and a case-number mismatch is a gap, not a blocker. |

---

## What Helped Most

_TBD_

---

## What I Had to Fix

_TBD: concrete examples where an AI suggestion was wrong or over-engineered, and what the final design became._

---

## What AI Struggled With

_TBD_
