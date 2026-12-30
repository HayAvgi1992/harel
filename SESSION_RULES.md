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
   - `ASSIGNMENT.md` (re-check the exact requirement wording)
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
| _TBD_ | _Filled in once the core decisions in DECISIONS.md are accepted._ |
| Keep layers clean | Routes → Services → Data access. |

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
- _Add domain-specific rules once the assignment is known. Insurance data may include PII, so plan for masking it in logs._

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
