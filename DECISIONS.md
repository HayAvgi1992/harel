# Design Decisions

Each decision follows the same format. **Status** is `Proposed`, `Accepted` or `Superseded by §N`.

```
## N. <Topic>

Status: Proposed

**Context:** what problem this solves / which requirement drives it

**Options considered**
- A: …
- B: …

**Decision:** …

**Why**
- …

**Trade-off**
What we give up, and when we would choose differently.
```

---

## 1. Tech Stack

Status: **Proposed** (waiting for the assignment)

**Context:** We need a stack that satisfies the assignment, that we can defend in the interview, and that lets the reviewer run everything in one command.

**Options considered**
- A: Python 3.11+ · FastAPI · PostgreSQL · pytest · docker-compose. This is the stack we used in `mcareers`, so the setup patterns are proven and fast for us.
- B: Whatever stack the assignment specifies, or whatever Harel uses internally (to confirm: likely .NET / Java in an insurance company).
- C: _Other, depending on the assignment (e.g. a frontend is required → add React / TypeScript)._

**Decision:** TBD

**Why**
- TBD

**Trade-off**
TBD
