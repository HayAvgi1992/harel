# CLAUDE.md

Entry point for Claude (and any developer) working in this repository.

## Project brief

Home assignment for the **Harel Insurance (הראל ביטוח)** interview process.

- **What we're building:** an AI-based prior-authorization reviewer. It reads a case's medical documents (PDFs), extracts the key request and clinical data, summarizes the findings, applies simple decision logic and returns a structured JSON recommendation (`APPROVE` / `MANUAL_REVIEW`) with a reason. Full requirements are in [ASSIGNMENT.md](./ASSIGNMENT.md).
- **Audience:** Harel reviewers. They judge correctness, code quality, clarity and the reasoning behind our trade-offs.
- **Workflow:** plan first. No code is written for a story until that story is fully specified in PLAN.md and every decision it depends on is accepted in DECISIONS.md.

## Documentation map

| File | Purpose |
|------|---------|
| [ASSIGNMENT.md](./ASSIGNMENT.md) | Our summary of the assignment. Source of truth for requirements |
| [PLAN.md](./PLAN.md) | Build roadmap: phases → stories → tasks → acceptance criteria |
| [DECISIONS.md](./DECISIONS.md) | Architecture decisions and trade-offs |
| [SESSION_RULES.md](./SESSION_RULES.md) | Rules for every implementation session |
| [AI_USAGE.md](./AI_USAGE.md) | How AI was used, and what we corrected |
| [README.md](./README.md) | How to run, test and use the project |

Session rules are loaded below and apply to every session:

@SESSION_RULES.md

## Tech stack

_Copied from accepted decisions in [DECISIONS.md](./DECISIONS.md)._

| Layer | Choice |
|-------|--------|
| Language / runtime | Python 3.11+ (§1) |
| Interface | CLI only, core in `review_case(documents) -> result` (§2) |
| PDF extraction | pdfplumber, text page by page (§4) |
| LLM | Anthropic Claude via the official `anthropic` SDK; structured output into Pydantic models; model from env var or `.env` (python-dotenv), default `claude-opus-5-6` (§5) |
| Schemas | Pydantic |
| Storage | None. Results are output only (§2) |
| Testing | pytest; fictional test data; fake LLM client; opt-in live end-to-end test (§8) |
| Lint / format | ruff (lint + format) (§8) |
| Run (local) | `pip install` + one CLI command. Docker is a nice-to-have (§2) |

## Code conventions

### General
- Write the smallest solution that satisfies the current story. Don't add abstractions for future features.
- Readability comes before cleverness. A reviewer should follow the code without us explaining it.
- Keep layers clean: CLI → `review_case` service → ingestion / extraction / rules. Each module has one responsibility (see Module boundaries in PLAN.md).
- Keep functions focused and use descriptive names, avoiding non-standard abbreviations.
- Only add comments that explain *why*, never *what*.
- Never leave dead code, commented-out code or debug prints.
- Logging: standard `logging` in every module. Each stage logs start, each attempt, and stop with its reason, so a failure shows which stage it fell in. Never log document text or patient identifiers.
- Configuration comes from environment variables; a `.env` file is loaded automatically (python-dotenv), with shell variables taking precedence. Keep `.env.example` up to date and never commit `.env`.

### Errors and validation
- Validate all input at the boundary and reject unknown or invalid data with a clear error.
- Fail with a clear error message and a non-zero exit code. Keep error output consistent.
- Never leak stack traces or internals in responses.

### Style
- Python 3.11+, full type hints on public functions.
- `ruff check` and `ruff format` must pass before every commit.
- snake_case for functions, variables and modules; PascalCase for classes and Pydantic models.
- Clinical rules and thresholds live in config, not in rule code (DECISIONS §6).
- Fixed values (limits, messages, prompt, labels, defaults) live in `priorauth/config.py`, in the class named after the module that uses them, never as constants at the top of a module (DECISIONS §11).

### Testing
- Test behavior, not implementation.
- Every story needs at least a happy-path test and one failure-path test.
- The full suite runs with one command, documented in README.md.

### Git
- Never commit or push unless explicitly asked.
- Small commits that each do one logical thing, formatted as `<type>: <summary>`, where type is one of `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.

## Commands

```bash
# install (once)
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# run
python -m priorauth <case_dir> [--output <file>]

# test
pytest

# lint / format
ruff check && ruff format --check
```
