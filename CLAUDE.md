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
| [INTERVIEW_PREP.md](./INTERVIEW_PREP.md) | Q&A cheat sheet for the follow-up interview |
| [README.md](./README.md) | How to run, test and use the project |

Session rules are loaded below and apply to every session:

@SESSION_RULES.md

## Tech stack

_Pending [DECISIONS.md §1](./DECISIONS.md). Copy the accepted choices here._

| Layer | Choice |
|-------|--------|
| Language / runtime | TBD |
| Framework | TBD |
| Storage | TBD |
| Testing | TBD |
| Lint / format | TBD |
| Run (local) | TBD (e.g. docker-compose) |

## Code conventions

### General
- Write the smallest solution that satisfies the current story. Don't add abstractions for future features.
- Readability comes before cleverness. A reviewer should follow the code without us explaining it.
- Keep layers clean: routes/controllers → services → data access. Each module has one responsibility (see Module boundaries in PLAN.md).
- Keep functions focused and use descriptive names, avoiding non-standard abbreviations.
- Only add comments that explain *why*, never *what*.
- Never leave dead code, commented-out code or debug prints.
- Configuration comes from environment variables. Keep `.env.example` up to date and never commit `.env`.

### Errors and validation
- Validate all input at the boundary and reject unknown or invalid data with a clear error.
- Use meaningful HTTP status codes and a consistent error response shape.
- Never leak stack traces or internals in responses.

### Style
- _Stack-specific rules (type hints, formatter, naming, file layout) go here after DECISIONS.md §1 is accepted._

### Testing
- Test behavior, not implementation.
- Every story needs at least a happy-path test and one failure-path test.
- The full suite runs with one command, documented in README.md.

### Git
- Never commit or push unless explicitly asked.
- Small commits that each do one logical thing, formatted as `<type>: <summary>`, where type is one of `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.

## Commands

_TBD after Story 0.1._

```bash
# install
# run
# test
# lint / format
```
