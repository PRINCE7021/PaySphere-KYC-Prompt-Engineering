# System Architecture — PaySphere KYC & Loan Document Summary Assistant

**Project:** Case Study No. 67 — Variant B (`PaySphere — Bengaluru Merchant Onboarding & Working Capital Loans`)  
**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University

---

## 1. Architectural Overview & Hybrid Design

PaySphere processes ~500 merchant loan onboarding applications per month, each containing four plain-text/JSON document sections:
1. `[SECTION 1: MAIN APPLICATION FORM]` — Merchant trade details, declared annual turnover, requested loan amount/tenure, GSTIN, registration ID, and 4 mandatory KYC flags.
2. `[SECTION 2: GST CERTIFICATE]` — Registered GSTIN, GST-reported annual turnover, and registration status.
3. `[SECTION 3: BANK STATEMENT SUMMARY & NACH MANDATE]` — Bank reference, 12-month verified annual credits, cancelled cheque verification, NACH mandate amount, and NACH tenure.
4. `[SECTION 4: BUSINESS REGISTRATION DOCUMENT]` — Registration ID (`UDYAM` / `ROC`), entity type, registered city, address proof verification, and beneficial owner verification.

Rather than sending raw customer packets into a single unvalidated mega-prompt, the system enforces a **4-Stage Hybrid Python + LLM Prompt Chaining Architecture** where:
- **Deterministic Python handles security, validation gates, arithmetic, and compliance locks** (PII scrubbing, JSON schema checks, exact INR/%/month variance math, normalized string ID equality, deterministic `risk_rating` thresholds, and the non-overridable `PENDING_OFFICER_SIGN_OFF` lock).
- **Configured LLMs (via `src/llm_client.py`) handle semantic document extraction (`Stage 2`) and contextual narrative summarization (`Stage 4`)** when API credentials are provided in `.env`, while falling back transparently to a documented `deterministic_python_fallback` parser whenever running offline or under `--mode deterministic`.

> [!IMPORTANT]
> **Input Scope & OCR Boundary:** The current system ingests structured plain-text (`.txt`) and synthetic JSON (`.json`) packets only. **OCR is NOT implemented**; scanned PDFs, handwritten forms, and image attachments are unsupported without adding an upstream OCR stage.

---

## 2. End-to-End 4-Stage Pipeline Flow

```mermaid
flowchart TD
    IN["Raw Merchant Packet (.txt)"] --> S1["Stage 1: src/pii_scrubber.py<br/>scrub_pii() + verify_pii_gate()"]
    S1 -->|Fail Gate 1| E1["PIIGateError: Stop Execution"]
    S1 -->|Pass Gate 1: PII Scrubbed Text| MODE{"Mode Selector<br/>(auto | llm | deterministic)"}

    MODE -->|".env key present (auto or llm)"| PL["PromptLibraryLoader<br/>prompts/prompt_library.md"]
    PL --> API["LLMClient.complete_json()<br/>(OpenAI-Compatible HTTP)"]
    API -->|HTTP / Schema Error in auto| FB["extract_deterministic()<br/>method: deterministic_python_fallback"]
    API -->|HTTP Error in strict llm| E2["LLMUnavailableError"]
    API -->|Success: llm_api| S2["Stage 2: src/fact_extraction.py<br/>Structured Facts + Provenance + Null Preservation"]
    MODE -->|"deterministic or no API key in auto"| FB
    FB --> S2

    S2 --> G2["Gate 2: validate_stage_2()<br/>Numeric strict typing + required blocks"]
    G2 --> S3["Stage 3: src/validation.py<br/>run_completeness_and_consistency()"]
    S3 --> G3["Gate 3: validate_stage_3()<br/>5 Cross-Doc Checks + Missing KYC Audit"]
    G3 --> S4["Stage 4: Pipeline Officer Pack<br/>build_stage_4() + validate_stage_4()"]
    S4 --> G4["Gate 4: HITL Lock Enforced<br/>approval_status = PENDING_OFFICER_SIGN_OFF<br/>ai_decision_prohibited = true"]
    G4 --> OUT["Outputs: JSON Summaries, CSV Reports,<br/>Per-Case Officer Notes"]
```

---

## 3. Repository Module Breakdown

| Module / File | Responsibility | Key Functions / Classes |
| :--- | :--- | :--- |
| [`src/pii_scrubber.py`](../src/pii_scrubber.py) | Stage 1 privacy boundary; masks direct PII before external LLM calls and verifies zero residual leaks or missing document headers | `scrub_pii()`, `verify_pii_gate()`, `detect_sections()`, `PIIGateError` |
| [`prompts/prompt_library.md`](../prompts/prompt_library.md) | Central versioned prompt catalog (`v1.0`, `v1.1`, `v1.2`) + all 9 reusable component templates wrapped in machine-loadable HTML comment tags | `<!-- PROMPT_ID: ... \| VERSION: ... -->` blocks rendered dynamically at runtime |
| [`src/llm_client.py`](../src/llm_client.py) | Lightweight `.env` loader, dynamic prompt parser/renderer, and OpenAI-compatible HTTP client with retry/backoff and honest `API_UNAVAILABLE` errors | `load_env_file()`, `PromptLibraryLoader`, `LLMClient`, `LLMConfig`, `extract_json_from_text()` |
| [`src/fact_extraction.py`](../src/fact_extraction.py) | Stage 2 fact extractor supporting `auto`, `llm`, and `deterministic` modes; records `extraction_method`, `extracted_fields` provenance, and versioned `null` rules | `extract_facts()`, `extract_deterministic()`, `split_sections()` |
| [`src/validation.py`](../src/validation.py) | Stages 2, 3, and 4 deterministic validation gates, numeric/ID comparisons, configurable INR variance tolerance, risk scoring, and forbidden-decision blocking | `validate_stage_2()`, `run_completeness_and_consistency()`, `validate_stage_3()`, `validate_stage_4()`, `ValidationGateError` |
| [`src/pipeline.py`](../src/pipeline.py) | CLI & batch orchestrator chaining Stages 1–4 across all 50 packets and emitting structured JSON, CSV reports, and Markdown officer briefs | `process_single_application()`, `run_batch()`, `main()` |
| [`src/model_comparison.py`](../src/model_comparison.py) | Executes automated `fast` vs. `reasoning` API benchmarks when configured (or marks `NOT_EXECUTED_API_UNAVAILABLE`) alongside historical browser evidence | `run_comparison()`, `evaluate_api_role()` |
| [`src/evaluate_benchmark.py`](../src/evaluate_benchmark.py) | Runs `v1.0` -> `v1.1` -> `v1.2` comparison across 50/30 cases, deterministic Python repeatability (`10` runs), and live LLM API 10-run reliability check | `evaluate_all()`, `run_llm_10_run_reliability()` |
| [`src/viva_demo.py`](../src/viva_demo.py) | Interactive CLI demo allowing real-time inspection of Stages 1–4, mode switching, and live INR variance tolerance tuning (`--tolerance`) | `run_demo_case()`, `apply_dynamic_tolerance()` |
| [`src/generate_synthetic_data.py`](../src/generate_synthetic_data.py) | Reproducible synthetic packet generator (`Faker("en_IN")`, `seed=42`) producing 50 packets (`32` clean, `18` defective) and ground truth | `build_all_packets()` |
| [`src/generate_report_pdf.py`](../src/generate_report_pdf.py) | Compiles the strictly 3-page monochrome academic submission PDF via `reportlab` | `build_pdf()` |
| [`tests/`](../tests/) | Automated `unittest` suite covering PII scrubbing, prompt loading/mocked LLM, cross-doc validation gates, pipeline integration, and benchmark outputs | `test_pii.py`, `test_extraction.py`, `test_validation.py`, `test_pipeline.py`, `test_evaluation.py` |

---

## 4. Stage-by-Stage Data Contracts & Gates

1. **Stage 1 (`src/pii_scrubber.py` -> Gate 1):**
   - Redacts `Applicant Contact Name`, `Director/Owner/Proprietor/Authorized Signatory Name`, email addresses, multi-format Indian phone numbers, masked/raw PAN & Aadhaar patterns, UPI handles (`...@upi` etc.), unmasked 9–18 digit bank account numbers (preserving pre-masked `XXXX-4101`), and IFSC codes.
   - Replaces raw identifiers with structured tags (`[REDACTED_EMAIL]`, `[REDACTED_PHONE]`, `[REDACTED_TAX_REF]`, `[REDACTED_UPI_ID]`, `[REDACTED_BANK_ACCOUNT]`, `[REDACTED_IFSC]`).
   - Preserves merchant-level commercial fields (`merchant_trade_name`, `declared_gstin`, `declared_registration_id`, `declared_annual_turnover_inr`).
   - `verify_pii_gate()` blocks execution with `PIIGateError` if any residual email, phone, PAN, Aadhaar, UPI, or missing packet section is detected.
2. **Stage 2 (`src/fact_extraction.py` -> Gate 2):**
   - Prompt versions behave strictly as designed:
     - `v1.0`: Coerces absent numeric fields (`[NOT PROVIDED]`) to `0`, intentionally modeling the baseline flaw caught in Case Study evaluations.
     - `v1.1`: Adds negative constraints preserving absent fields as `null`, preventing `0`-coercion errors.
     - `v1.2`: Partitions extracted entities explicitly into `main_form` and `attachments` (`gst_certificate`, `bank_statement_summary`, `nach_mandate`, `business_registration`) and requires full 26-field provenance (`field_name`, `value`, `source_document`, `source_evidence`, `extraction_status`, `confidence`).
   - **Strict Live LLM Grounding & Gate 2 Validation (`_validate_and_ground_llm_evidence` + `validate_stage_2`):**
     - LLM responses missing `extracted_fields`, omitting provenance keys, violating `CANONICAL_STAGE2_FIELDS` coverage, or failing `nach_mandate`/type checks raise `ValidationGateError` under `mode="llm"` (or fall back with `INVALID_LLM_STAGE2_FALLBACK_USED` under `mode="auto"`), never marked successful (`"OK"`).
     - Each extracted field's `source_evidence` is verified against its corresponding section in `sanitized_document_text`. Any unsupported or ungrounded non-null claim is automatically downgraded to `extraction_status = "UNVERIFIABLE"`, `confidence = 0.0`, `evidence_verified = False`, and its field value is set to `None` before Stage 3 so downstream checks classify it as `UNVERIFIABLE_MISSING_DATA` / `MISSING_MANDATORY_FIELD`.
3. **Stage 3 (`src/validation.py` -> Gate 3):**
   - Evaluates 5 cross-document pairs (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`) and mandatory KYC presence.
   - Missing numeric inputs trigger `UNVERIFIABLE_MISSING_DATA` instead of false discrepancies.
   - Identifiers normalize case and whitespace (`.strip().upper()`) so exact digit/character transpositions (`1068` vs `1086`) are caught without false formatting noise.
   - Only `annual_turnover` and `loan_amount` honor `tolerance_pct`; `loan_tenure` and official tax/registration IDs enforce strict `0%` tolerance.
4. **Stage 4 (`src/pipeline.py` & `src/validation.py` -> Gate 4):**
   - Computes objective deterministic `risk_rating` (`LOW`, `MEDIUM`, `HIGH`), `next_action`, and human-readable officer brief.
   - `validate_stage_4()` asserts `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited == True`, and scans the note text to block autonomous approval/rejection phrasing (`APPROVED`, `AUTO_APPROVED`, `LOAN_REJECTED`, etc.).

---

## 5. Configuration & Execution Modes

Configured via `.env` (copied from [`.env.example`](../.env.example); never committed):
- `PAYSPHERE_MODE=auto | llm | deterministic`:
  - `auto`: Calls configured LLM API (`fast` role) via `src/llm_client.py` if `LLM_API_KEY` is present and valid; otherwise logs a clear warning and uses `deterministic_python_fallback`.
  - `llm`: Strictly requires a valid LLM API key and raises `LLMUnavailableError` rather than falling back silently.
  - `deterministic`: Skips network calls and runs the local Python extraction fallback directly for offline reproducible verification.
- Separate optional credentials support comparing `fast` (`LLM_*`, e.g., `gpt-4o-mini`) vs. `reasoning` (`REASONING_*`, e.g., `deepseek-reasoner`) endpoints via `src/model_comparison.py`.
