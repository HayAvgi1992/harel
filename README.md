# harel

_TBD: one-paragraph description of what the project does._

---

# Design Goals

- TBD

---

# Architecture Overview

_TBD: diagram_

---

# Prerequisites

- Python 3.11+
- Anthropic credentials, for live runs only (tests don't need them)

---

# How to Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
cp .env.example .env               # optional: API key, model or effort

python -m priorauth <case_dir>                   # print the result JSON
python -m priorauth <case_dir> --output out.json # or write it to a file
```

`<case_dir>` is a folder with the case's PDF documents. Logs and errors go to stderr, so stdout holds only the JSON.

> **Current state:** the command returns a fixed placeholder (`MANUAL_REVIEW`). The review pipeline isn't wired in yet.

| Exit code | Meaning |
|-----------|---------|
| `0` | Review completed (`APPROVE` or `MANUAL_REVIEW`) |
| `1` | Unexpected error |
| `2` | Bad input: arguments, case folder or output path |

| Variable | Default | Meaning |
|----------|---------|---------|
| `PRIORAUTH_MODEL` | `claude-opus-5-6` | Claude model used for extraction |
| `PRIORAUTH_EFFORT` | `high` | Effort level: `low`, `medium`, `high`, `xhigh`, `max` |

`.env` in the working directory is loaded automatically. Variables already set in your shell take precedence over it.

---

# Running Tests

```bash
pytest                              # full suite, no credentials or network needed
ruff check && ruff format --check   # lint and format
```

---

# Example Requests

_TBD_

---

# Output

The required output shape is returned **exactly as specified** in the assignment. After the required keys, we added three sections **on purpose**:

| Section | What it holds |
|---------|---------------|
| `non_critical_gaps` | Issues that don't block approval, each with a `code` and a `description` |
| `checks` | Each approval criterion (C1–C4) with pass/fail and its citations (document, page, quote) |
| `extracted_details` | Extracted fields that have no place in the required keys (physician, diagnoses, facility, nodule characteristics, PET-CT, risk scores, procedure rationale) |

Nothing required was changed or removed. The full output for the sample case is in `output/`.

---

# Assumptions

_Copied from PLAN.md → Assumptions._

---

# Current Limitations

- Only readable, text-based PDFs are supported (no OCR).
- Patient identity is read from labeled header lines. A different header format isn't extracted automatically; the case goes to `MANUAL_REVIEW` instead of sending identifiers to the LLM (privacy over format flexibility).
- Name redaction covers the identifier forms we find. Unexpected spelling variants could slip through.
- De-identified clinical text is sent to an external LLM provider (Anthropic). **Zero data retention isn't supported:** the default model requires 30-day retention on the provider side, and the alternative we tested, `claude-opus-5-5`, rejects our schema as too large. Privacy rests on removing patient identifiers before anything is sent.
- A correct value can be discarded if the model paraphrases instead of quoting, or gives a number in other units than its quote (it then counts as missing and the case goes to manual review).
- Only the patient's identity and age and the nodule's lobe, size and Lung-RADS category are compared across documents. If two documents give a different SUVmax, FEV1 or DLCO, the output shows the value from the document that is the authority on it and doesn't mention the difference.
- _More TBD_

---

# Possible Future Improvements

- HTTP API on top of `review_case` (no logic changes needed)
- A database for storing review results
- A cache keyed by document content, so the LLM isn't called again for the same case
- Docker image
- Local named-entity recognition (NER) to redact identifiers in any format before an LLM call
- OCR, or sending PDFs directly to the LLM, for scanned or layout-heavy documents
- _More TBD_

---

# Project Documentation

| File | Purpose |
|------|---------|
| ASSIGNMENT.md | Assignment summary and requirements |
| PLAN.md | Build roadmap |
| DECISIONS.md | Architecture decisions and trade-offs |
| SESSION_RULES.md | Development rules per session |
| AI_USAGE.md | AI usage and development process |
