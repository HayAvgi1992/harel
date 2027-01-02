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

## Decision Agenda

Decide in this order. Later decisions depend on earlier ones.

| § | Topic | Status | Blocks |
|---|-------|--------|--------|
| 1 | Language and runtime | **Accepted** | Everything |
| 2 | Interface (CLI / API) | **Accepted** | Code structure, run instructions |
| 3 | Pipeline architecture: where AI ends and code begins | **Accepted** | §4–§8 |
| 4 | Document ingestion (PDF → model input) | **Accepted** | Extraction stories |
| 5 | LLM provider, model and structured output | **Accepted** | Extraction stories |
| 6 | Decision rules: APPROVE criteria, material vs non-critical gap | **Accepted** | Decision logic stories |
| 7 | Output contract (exact vs superset) | **Accepted** | Output story |
| 8 | Testing strategy for a non-deterministic component | **Accepted** | All stories |
| 9 | Handling sensitive health data (PII / PHI) | **Accepted** | Logging, storage |
| 10 | Document type identification | **Accepted** | Extraction, C4 mapping |
| 11 | Fixed values in one file | **Accepted** | Code structure |


---

## 1. Language and Runtime

Status: **Accepted**

**Context:** We need a language with strong PDF tooling and LLM SDKs that the reviewer can run easily.

**Options considered**
- A: **Python 3.11+**. It has the best ecosystem for PDFs (pdfplumber, PyMuPDF) and LLMs (official SDKs, Pydantic for schemas), and it's proven in `mcareers`.
- B: TypeScript / Node. Good LLM SDKs and Zod for schemas, but weaker PDF tooling.
- C: .NET / Java. Possibly closer to Harel's internal stack, but slower to build in for this task and a heavier setup for the reviewer.

**Decision:** Python 3.11+.

**Why**
- The strongest PDF-parsing and LLM-SDK ecosystem.
- Pydantic gives us strict, validated schemas for the LLM's output (needed by §3).
- A proven setup from a previous project, so less time on tooling and more on the design.

**Trade-off:** If Harel's stack is .NET or Java, we don't show familiarity with it. The design itself (extract → validate → rules) carries over to any language.

---

## 2. Interface (Run Mode)

Status: **Accepted**

**Context:** The deliverables are run instructions and the full output for the sample case. No HTTP API is required.

**Options considered**
- A: **CLI only**: `python -m <pkg> <case_dir>` prints or writes the JSON.
- B: REST API only (FastAPI): `POST /cases` with a PDF upload.
- C: CLI first, with a thin FastAPI endpoint as a should-have.

**Decision:** A. **CLI only. No API for now.**

- The core logic lives in one function, `review_case(documents) -> result`. The CLI is a thin wrapper around it, so an API can be added later without changing any logic.
- **Docker is a nice-to-have**, not a should-have. `pip install` plus one command is enough.

**Why**
- The assignment doesn't ask for an HTTP API. An API brings upload handling, size limits and request validation, none of which are deliverables.
- Docker adds little here: no database, nothing to orchestrate, and the reviewer needs their own API key either way.

**Trade-off:** It doesn't look like a production service. We cover that by keeping the service boundary clean and listing what's missing as future improvements:
- HTTP API
- A database for storing review results
- A cache keyed by document content, so the LLM isn't called again for the same case

---

## 3. Pipeline Architecture: where AI ends and code begins

Status: **Accepted**

**Context:** The assignment wants an AI solution with "simple logic" and an explanation of how the recommendation is reached. The question is who makes the decision: the LLM or our code.

**Options considered**
- A: **LLM end-to-end.** One prompt with all documents returns the full JSON, decision included. Fastest to build, but the decision isn't reproducible or testable, and it's hard to explain why it approved.
- B: **LLM extracts, code decides.** The LLM fills a strict schema; code validates it, derives values, checks consistency and applies the rules.
- C: B, plus LLM-answered judgment fields with evidence quotes, where code still makes the final call.

**Decision:** B. **Our code makes the decision, not the LLM.**

1. **The LLM extracts only.** It returns structured fields from the documents, matching a strict schema.
2. **Our code:**
   - validates the extracted fields
   - derives values such as `coagulation_status` and age
   - checks for inconsistencies between documents
   - applies the APPROVE / MANUAL_REVIEW rules from the assignment
3. **The LLM may write the `reason` text** from the code's decision and findings, but it **cannot change the status**.

**Why**
- The decision must be deterministic, testable and explainable to a reviewer.
- An LLM decision can change between runs and can't be unit-tested.

**Trade-off:** More code and schema design than an end-to-end prompt. The rule for "the procedure matches the findings" is scoped to this procedure family rather than general, and we'll state that as a limitation. Any judgment field that does come from the LLM (e.g. "is tissue sampling recommended?") still enters our code as data, so the rules decide.

---

## 4. Document Ingestion

Status: **Accepted**

**Context:** The input is the case's PDF documents. We need to decide what the LLM actually receives.

**Options considered**
- A: **Local text extraction**, then send the text to the LLM.
- B: Send the PDF files directly to the LLM (native PDF input).
- C: OCR pipeline.

Libraries considered for A: **pdfplumber** (MIT, good layout and table handling), PyMuPDF (fast, but AGPL), pypdf (simple, loses layout).

**Decision:** A, with **pdfplumber**.

- Extract text **page by page, keeping page numbers**, so evidence can point to a document and page.
- Send the **extracted text** to the LLM, never the PDF files.
- **Not PyMuPDF:** its AGPL license isn't acceptable in an insurance product context.

**Unreadable documents** (damaged, or no text layer):
1. Extract what we can from the readable documents.
2. Return the JSON with every field we could fill. Missing fields are `null`.
3. If a field **required for the decision** is missing → `MANUAL_REVIEW`. The reason names the unreadable document and the missing field.
4. If no decision-required field is missing → decide normally and add a **non-critical gap** naming the unreadable document.

**A page with no text in an otherwise readable document** (e.g. one scanned page): the document stays readable, and a **non-critical gap** names the document and page, so nothing is skipped silently. A decision-required field that is missing as a result still leads to `MANUAL_REVIEW`.

**Why**
- **We control what reaches the LLM.** We can leave out personal details we don't want to share with an LLM, which protects customer privacy and keeps personal data away from the AI (see §9).
- **Cheaper in tokens:** the model gets plain text instead of extracting it from full PDFs.
- Deterministic and testable: the same PDF always gives the same text.

**Trade-off:** Layout-only information can be lost. For example, the form's "Standard / Expedited" checkboxes extract as the same character, though no required field depends on them. Documented assumption: the PDFs are readable text PDFs. For scanned or layout-heavy documents, OCR or native PDF input are future improvements.

---

## 5. LLM Provider, Model and Structured Output

Status: **Accepted**

**Context:** Extraction (§3) must return valid, typed data matching our schema, from de-identified clinical text (§4, §9).

**Options considered**
- Provider: **Anthropic Claude** / OpenAI / a local model (e.g. via Ollama).
- Calls: **one call per document** / one call with all documents.

**Decision**

1. **Provider:** Anthropic Claude through the official Python SDK, with structured output matching our Pydantic schema.
2. **Model:** read from an environment variable. Default `claude-opus-5-6`. The effort level is set explicitly in config rather than left to the model's default: `PRIORAUTH_EFFORT`, default **`high`** (the model's own default is `medium`). Extraction feeds a clinical decision, so we favor accuracy over cost; the volume is a handful of calls per case.
   - **Configuration source:** environment variables, plus a `.env` file in the working directory loaded automatically with `python-dotenv`. Shell variables take precedence over the file. One extra dependency is worth a frictionless run for the reviewer: copy `.env.example`, edit, run. No manual `source` step.
3. **Trust checks on every extracted value:**
   - Every field may be `null`, so the model can say "not found" instead of inventing a value.
   - Every value carries a **quote** and its **document / page** location.
   - Code verifies the quote actually exists in the text we sent. **Unverified values are discarded and treated as missing.**
   - **A number or code must also appear in its own quote**, because a genuine quote could come with a wrong value (e.g. `4A` with the quote "Lung-RADS Category: 3"). This covers Lung-RADS, CPT codes, nodule size, SUVmax, FEV1, DLCO, age, risk scores, and lab results (test name, value and the range's numbers). Text and yes/no values can't be checked this way; their quotes are shown in the output for human review. A correct number in other units ("1.8 cm" for 18 mm) is dropped, which fails safe.
   - On a failed or truncated response (incl. a schema-enforcement failure), **retry once**. If it fails again, the fields are missing → `MANUAL_REVIEW` (per §4).
   - **A model refusal counts as a failed call**, with the same single retry. The API's option to retry a refused request on a different model is deliberately **not used**: one known model produces every result.
   - **The SDK's own retries are kept** (up to two, with a wait in between). They cover connection problems, rate limits and server errors, and are separate from our single retry.
   - **The failure reason says what went wrong** (no credit, invalid API key, rate limit, refusal and so on) in our own words, in the output as well as the logs. The API's raw message is never shown, because it could contain document text.
   - **Schema shape:** every field is required but may be `null`, because an optional field can be skipped silently. Fields that are naturally lists use an empty list for "not found". **Tested live (2027-01-02):** `claude-opus-5-6` accepts the schema. `claude-opus-5-5` rejects it with "compiled grammar is too large", even though it's within that model's limit of 16 nullable fields.
   - **The LLM returns the quote and page; code adds the document.** Each call covers one document, so code already knows which one, and a filename (which could contain a patient's name) is never sent.
4. **One LLM call per document**, all using the same clinical schema, run **in parallel**, for readable documents only. Code merges and compares the results.
5. The `reason` text is decided in §7. Either way, the status is fixed by code (§3).

**Why one call per document, not one call for all documents**
- Code can compare values across documents and decide what's a material inconsistency and what's only a non-critical gap (§6).
- With one combined call, the model would merge everything into one answer and the comparison would happen inside the model. That breaks our rule that code makes the decision.
- Cost is 5 calls instead of 1, still a few cents per case, and the calls run in parallel.

**Why Claude, not a local model**
- A local model was rejected: lower extraction quality and a heavy setup for the reviewer.
- Since §9 already removes identifiers, the LLM only sees de-identified clinical text, so most of what a local model would protect is already protected.

**Trade-off**
- We depend on an external provider and its availability.
- **Data retention:** the default model requires 30-day data retention on the provider side. An organization with a zero-data-retention agreement would need a model that supports it. `claude-opus-5-5` does, but it rejects our current schema (see Schema shape), so **zero data retention isn't supported: a known limitation**. We don't shrink the schema for it, because our privacy rests on redacting before sending (§9), not on a retention agreement. What's retained is de-identified clinical text only (§9). Listed in the limitations.
- The quote check can reject a correct value if the model paraphrases instead of quoting. That fails safe (missing → manual review), and the prompt asks for verbatim quotes.

---

## 6. Decision Rules: APPROVE criteria, material vs non-critical gap

Status: **Accepted**

**Context:** This is where the decision is made (§3). No REJECT path is required, so **every failed or unclear check leads to `MANUAL_REVIEW`**, never to a denial. Doubt goes to a human (assumption A6).

**Overall rule:** `APPROVE` only if criteria C1–C4 pass **and** no decision-required field is missing **and** there's no material inconsistency. Otherwise `MANUAL_REVIEW`, and the reason lists every failed check.

**Principle:** the LLM only extracts facts with verified quotes (§5). It never judges plausibility or clinical fit. Every judgment below is a code rule over extracted, verified data.

### APPROVE criteria as code rules

**C1. Suspicious nodule requiring workup**
- Rule: a nodule was found **and** its Lung-RADS category is in the configured *suspicious set*.
- **Suspicious set: `4A`, `4B`, `4X` (category 4 and above).**
- **Source: the ACR Lung-RADS reporting standard** (American College of Radiology). The documents only give a value; they don't define the scale.
- The suspicious set lives in **config, in one place, with the source named next to it**, so it's easy to change.

**C2. Medical recommendation for tissue sampling**
- Rule: the extracted "tissue sampling recommended" fact is present, with a verified quote.
- If any document advises against tissue sampling → `MANUAL_REVIEW`, even if another recommends it.

**C3. Procedure matches the findings and the patient**
- The request has **no lobe field**, so we don't compare lobe to lobe.
- Rule: a **lung biopsy CPT code** is requested (31629) **and** there's a **documented reason for choosing the procedure that refers to the lesion's location**, with a verified quote.
- The LLM only extracts the reason and its quote. It doesn't judge whether the reason is plausible.
- **"Refers to the location" is checked by code:** the quote must contain a location word from a list in config (e.g. "peripheral", "lobe", "RUL"). It proves the location is mentioned, not that the reasoning is right; the quote is shown for human review.
- The procedure and CPT codes count only from the **request form**. Notes can mention codes that aren't being requested.
- **Every requested CPT code must be on the expected list in config** (31629, 31632, 77012). Any other code, or a code on the form that couldn't be verified → `MANUAL_REVIEW`, so an unrelated service is never approved along with the biopsy.
- If the link is unclear or the quote is missing → `MANUAL_REVIEW`.

**C4. No clear contraindication in the pre-procedure tests**
- An **explicit mapping in config** lists each expected test, the document it comes from, and what "OK" means **according to that document itself**:

| Expected test | Source document | "OK" means |
|---|---|---|
| Coagulation (PT, INR, PTT) | Laboratory results | Every value within **the lab's own printed reference ranges** → `coagulation_status = "Normal"` |
| Lung function (FEV1) | Pulmonary function test report | The **report's own conclusion** says the patient can tolerate the procedure, as a verified quote |

- Rule: every expected test is **present and OK**.
- A reference range that's missing or can't be read → `MANUAL_REVIEW`. `coagulation_status` is `"Normal"` when every value is in range, `"Abnormal"` when any is outside, otherwise `null`.
- **No fixed clinical cut-offs** (e.g. no "FEV1 ≥ 40%"). We rely on each report's own reference ranges and conclusion.
- A missing test, a missing FEV1 value or a missing conclusion → `MANUAL_REVIEW`, naming the missing test. Never a denial.
- The mapping must be easy to extend with more tests later, by adding a config entry rather than code.

**Malignancy risk score (e.g. Brock, Mayo):** extracted and included in the `reason`, but it **doesn't change the decision**. Missing → non-critical gap only.

### Decision-required fields

Missing → `MANUAL_REVIEW` (per §4):
- patient identity
- Lung-RADS category
- the tissue-sampling recommendation
- lung biopsy CPT code and procedure
- the procedure-choice reason referencing the lesion location
- every expected test in the C4 mapping

Not decision-required (missing → non-critical gap only): case number, nodule lobe or size (C1 needs one of them), DLCO, SUVmax, PET-CT result, malignancy risk score, facility, physician, diagnoses, requested date.

### Material inconsistency vs non-critical gap

Code compares only the structured fields extracted from each document; free-text narrative isn't compared.

| Check | Type | Sample case |
|---|---|---|
| Name, DOB or MRN differs between documents | **Material** | All match |
| One document states two different patients | **Material** | None |
| Nodule lobe, size (largest dimension) or Lung-RADS differs between documents | **Material** | All agree: RUL, 18 mm, 4B |
| A stated age is off by 1 from the age computed from the DOB | Non-critical gap | Form and notes say 72; computed age is 73 |
| A stated age is off by more than 1 (possibly another patient's record) | **Material** | None |
| CPT 31632 ("each additional lobe") requested, but only one lobe targeted | Non-critical gap | Yes |
| A referenced report is missing, but its result is quoted elsewhere | Non-critical gap | PET-CT report |
| A page with no text in an otherwise readable document (§4) | Non-critical gap | None |
| A value dropped because its quote couldn't be verified (§5), when the decision doesn't need it | Non-critical gap naming the document and field, so the `null` is explained | None |
| An expected document is missing or unreadable | Material if it holds a decision-required field, otherwise a non-critical gap | None |

**Expected result for the sample case:** `APPROVE` with 3 non-critical gaps.

**Trade-off**
- Relying on each report's own reference ranges and conclusions avoids inventing clinical thresholds. The cost is that a report without a clear conclusion always goes to manual review.
- Where the line between material and non-critical gap sits is a judgment call. It's explicit, configurable, and every non-critical gap is shown to the human reviewer.
- C3 is scoped to this procedure family (bronchoscopic lung biopsy), not general.

---

## 7. Output Contract

Status: **Accepted**

**Context:** The required JSON shape doesn't include all the fields we must extract (R2, R3), and it has no place for the checks or the non-critical gaps. The `reason` and `finding` texts must come from somewhere.

**Options considered**
- A: Exactly the required shape, nothing more.
- B: **The required keys, exactly as specified, plus extra sections after them.**
- For `reason`: a **template filled in by code**, or a second LLM call that writes it from the decision.

**Decision:** B, with `reason` from a template.

1. **The required keys stay exactly as specified.** Nothing required is changed or removed.
2. **Three extra sections, added on purpose, after the required keys:**
   - `non_critical_gaps`: a list of items, each with a `code` and a `description` (e.g. `AGE_MISMATCH`: "Stated age 72, computed age 73"). They're reported but don't block approval. *(Deliberately named "non-critical gaps", not "warnings".)*
   - `checks`: C1–C4, each with pass/fail and its **citations** (document, page, quote).
   - `extracted_details`: everything we extract that has no place in the required keys: physician, diagnoses, facility, nodule characteristics, PET-CT, malignancy risk scores, and the reason for choosing the procedure.
3. **Missing values are `null`** (§4).
4. **`reason` is built by a template in code** from the checks and extracted values. For `APPROVE` it summarizes the supporting findings (including the risk score); for `MANUAL_REVIEW` it lists every failed check and missing field.
5. **`clinical_summary.finding` is built by code** from the Lung-RADS result and the nodule location (e.g. "Suspicious right upper lobe pulmonary nodule").
6. **When several documents state the same fact, the output shows the value from the document that is the authority on it** (e.g. the CT report for the nodule, the lung-function report for FEV1), and another document's value only if that one doesn't state it. The mapping is in `config.Report`. Procedure and CPT codes come only from the request form (§6).
7. **Patient fields that differ between documents are `null`.** We never pick one of two patients; the reason names the documents.
8. **The `reason` quotes the procedure rationale word for word** from the verified quote, not in the LLM's wording.
9. **The sample case's output is committed** under `output/` (deliverable D3).

**Why**
- Anything that reads only the required keys keeps working.
- The extra sections show the reasoning the assignment asks us to explain, with evidence a human reviewer can check.
- A template reason is the same every run, testable, needs no extra LLM call, and can never contradict the status (§3).

**Trade-off:** The template's wording is less natural than LLM prose. Per assumption A5, the reason is judged on meaning, not exact wording. The output is larger than the required shape, so the README and the submission email state clearly what was added and why.

---

## 8. Testing Strategy

Status: **Accepted**

**Context:** The LLM is non-deterministic and needs credentials, and the sample PDFs aren't in the repo (`harel_task/` is git-ignored). Tests from a clean clone must still run and prove the decision logic.

**Options considered (test data)**
- A: **Fictional test data we write ourselves**: short text documents and fake LLM answers modeled on the real ones.
- B: Recorded real Claude answers from one run on the sample case.

**Decision:** A, fictional test data. **Nothing derived from the real documents goes in the repo, except the required sample output (§7).**

**Tools:** pytest for tests, ruff for linting and formatting.

**Fixture PDFs are generated at test time** with a dev-only PDF writer (`reportlab`) from fictional text. No binary fixtures in the repo: the test data stays readable and reviewable as text.

**Test layers**
1. **Unit tests (no LLM, no PDFs):**
   - criteria C1–C4
   - the material vs non-critical gap table
   - deriving `coagulation_status` and age
   - quote verification (§5): an unverified value is discarded
   - privacy leak test (§9): the text sent to the LLM contains none of the patient's identifiers
   - the `reason` and `finding` templates
2. **Pipeline test:** the full `review_case` with a **fake LLM client** returning prepared answers. Deterministic, runs anywhere.
3. **Failure paths**, each ending in `MANUAL_REVIEW` with a clear reason that names what failed:
   - an unreadable PDF holding a decision-required field
   - a missing expected test (e.g. no coagulation results)
   - an extracted value whose quote isn't in the sent text
   - an LLM call that fails, and fails again on retry
   - unreadable patient identity / identity mismatch between documents
4. **End-to-end test (opt-in):** the real sample PDFs plus a live Claude call, checked against the expected-values table in ASSIGNMENT.md. **Skipped** unless a case-folder path and credentials are set.

**Why**
- Every rule and every failure path is proven without an LLM or real data.
- Fictional data makes edge cases easy (abnormal coagulation, missing conclusion) that the single real case doesn't have.
- No real-document content leaks into a public repo.

**Trade-off:** Fake LLM answers can drift from how the real model behaves. The opt-in end-to-end test on the real case covers that, but it needs the PDFs and credentials, so it isn't part of the default run.

---

## 9. Sensitive Health Data: the LLM never sees patient identifiers

Status: **Accepted**

**Context:** The output must contain the patient's name, date of birth and MRN, but §4 keeps personal details away from the LLM. Who extracts the identifiers?

**Options considered**
- A: **Code reads the identifiers and redacts them before the LLM call.**
- B: The LLM extracts everything, identifiers included.

**Decision:** A. **Our code reads the identifiers; the LLM never sees them.**

1. Code extracts **name, date of birth, MRN and case number** from the labeled header lines. It looks for known label variants: `Patient`, `Beneficiary Name`, `Name`, `DOB`, `Date of Birth`, `MRN`, `Medical Record`, and the case / tracking number.
2. Before any LLM call, code **replaces every mention of the patient** (including forms like "Mrs. Johnson") with placeholders such as `[PATIENT]`, and **deletes** the Medicare ID, address and phone numbers.
3. The LLM receives **only clinical text without identifiers**. It doesn't need identity to extract clinical findings. Identity is only needed for the output, and code reads it from the headers.
4. **Identity cross-check:** matching name, date of birth and MRN across documents is an exact code check. A mismatch is a **material inconsistency** → `MANUAL_REVIEW` (see §6).
5. **Fail safe:** if identity can't be read (e.g. a different header format), the fields are `null` and the case goes to `MANUAL_REVIEW`. We **never fall back** to sending identifiers to the LLM.
6. **Withheld text:** a document whose own name or date of birth can't be read can't be redacted reliably, so its text is **not sent to the LLM** at all. The same applies when one document states two different identities (e.g. another patient's page filed in it). It's then treated like an unreadable document (§4), and two different identities are also a material inconsistency (§6). A missing MRN alone doesn't withhold a document, because the request form doesn't state one.
7. **Redaction is case-wide:** an identifier found in any document is removed from all of them. Report and accession numbers that contain the MRN are replaced whole.
8. **All phone numbers, email addresses and postal addresses are deleted**, the clinics' included. Code can't tell reliably whose they are, and no extracted field needs them.

**Why**
- Sending patient data to an external AI provider is only acceptable under a contract that guarantees zero data retention. We can avoid it, so we do.
- Identity checks become deterministic and exact instead of depending on a model.

**Option B, rejected:** simpler and works on any layout, but it exposes patient data to the AI provider and relies on a legal safeguard instead of a technical one.

**Trade-off we accepted: privacy over format flexibility.** We protect patient personal data and don't send it to an external AI, at the cost of flexible extraction across document formats. A new format fails safe to `MANUAL_REVIEW` instead of leaking identifiers to the LLM.

**Assumption:** documents carry labeled header lines, as in the sample case.

**Limitations**
- A document with a different header format won't have its identity extracted automatically.
- Redaction is based on the identifiers we found. A spelling variant we don't anticipate could slip through. The leak test (below) guards the known forms.
- A two-letter name such as "No" is redacted only next to another part of the name or a title. Alone it's left in place, because removing an ordinary "No" could reverse a clinical finding.
- A doctor or an ordinary word that shares the patient's name is redacted too.

**Future improvement:** local named-entity recognition (NER) before any LLM call, to find and redact identifiers in any format without sending them out.

**Required test (leak test):** the text sent to the LLM contains none of the patient's identifiers (name and its variants, DOB, MRN, Medicare ID, address, phone numbers).

**Also:** don't log raw document text or patient identifiers by default, and keep data in memory only (no persistence).

---

## 10. Document Type Identification

Status: **Accepted**

**Context:** The C4 expected-tests mapping ("coagulation comes from the laboratory results") and the cross-document checks need to know which document is which. Assumption A2 says type is decided by content, not filename.

**Options considered**
- A: **The LLM classifies the document's meaning against a fixed list in config**, with a verified quote of the title line.
- B: Code matches keywords in the title.

**Decision:** A.

- The type is extracted in the same per-document call as the other facts (§5), from the **fixed list in `clinical_rules.toml`**.
- The title quote is verified like every other value (§5).
- **Unknown type or unverified quote → `MANUAL_REVIEW`.**
- The fixed list is an assumption (A10). It's stated in the submission email and lives in config, so it's easy to extend.
- **Known types and required tests are two separate lists.** A known type is one we can recognize; a required test (§6, C4) is one that must be present. The **PET-CT report is known but not required**: it's recognized if it arrives, and the sample case still gives `APPROVE` without it.

**Why**
- Reuses the existing quote verification instead of adding a second mechanism.
- Classifying by meaning doesn't break when a title is worded differently ("Laboratory Report" vs "Lab Results").

**Trade-off:** A document of a type not on the list always sends the case to manual review, even if it's irrelevant to the decision. That's deliberate (A6): an unknown document is doubt, and doubt goes to a human. The fix is a config entry.

---

## 11. Fixed Values in One File

Status: **Accepted**

**Context:** Limits, error messages, the prompt, header labels and defaults were constants at the top of each module. Someone new who wants to change one has to search the codebase for it.

**Options considered**
- A: **One `config.py`, with one class per module.**
- B: Constants at the top of the module that uses them.

**Decision:** A. Each class in `config.py` is named after the module that uses its values (`Extraction`, `Identity`, `Ingestion`...). The modules hold only logic.

**Kept separate on purpose**
- **Clinical rules** stay in `clinical_rules.toml` (§6): they're medical knowledge, and someone clinical can review them without reading Python.
- **Values that differ per run** (API key, model, effort) stay in environment variables or `.env` (§5). Only their defaults are in `config.py`.
- **Types and the output contract** stay in `schemas.py`.

**Trade-off:** reading a module sometimes means opening a second file to see a value. In return there's one known place to change any of them.
