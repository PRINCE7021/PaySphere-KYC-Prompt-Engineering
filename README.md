# PaySphere KYC & Loan Document Summary Assistant

![Python](https://img.shields.io/badge/Python-3.9%2B-111111?style=flat-square)
![Topic](https://img.shields.io/badge/Domain-Prompt%20Engineering-111111?style=flat-square)
![Architecture](https://img.shields.io/badge/Pipeline-4--Stage%20Chained-111111?style=flat-square)
![Governance](https://img.shields.io/badge/Oversight-Human--in--the--Loop-111111?style=flat-square)
![Case Study](https://img.shields.io/badge/Case%20Study-No.%2067%20(Variant%20B)-111111?style=flat-square)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Program:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II)  
**Institution:** ITM Skills University | **Executive PDF:** [report/PaySphere_CaseStudy67_Report.pdf](report/PaySphere_CaseStudy67_Report.pdf)

---

## 1. Project Overview — What This Project Is & Why It Exists

**PaySphere** is a Bengaluru-based digital lending and merchant payments platform onboarding roughly **500 merchant loan applications per month**. Every merchant packet arrives as four distinct documents:
1. **Main Application Form** (declared turnover, loan amount, tenure, GSTIN, registration ID, KYC declarations)
2. **GST Certificate** (active registration status, GSTIN, GST-reported turnover)
3. **Bank Statement Summary & NACH Mandate** (12-month verified bank credit inflows, mandate loan amount, mandate tenure, cancelled cheque status)
4. **Business Registration Document** (Udyam / Karnataka Shops & Establishment registration ID, locality, address & beneficial owner verification)

### Why It Was Built
Today, PaySphere credit officers inspect these multi-page packets manually by hand, creating three operational bottlenecks:
- **Slow & Inconsistent Manual Review:** Officers spend ~12–15 minutes per packet reading figures across sections and drafting unstructured notes.
- **Silent Cross-Document Discrepancies:** Merchants frequently overstate annual turnover on the Main Form relative to verified bank credits, submit NACH mandates whose loan amount or tenure differs from the application form, or have subtle two-digit transpositions in Udyam/GST identifiers (`1068` vs. `1086`).
- **Missing Governance & PII Risk:** Unstructured AI usage leaves no verifiable audit trail, risks leaking personal identifiers (PII) to cloud models, and creates hallucination hazards if an LLM guesses missing values or tries to auto-approve/auto-reject credit.

**Solution:** This repository implements a **privacy-first, 4-stage chained AI & Python verification assistant** that scrubs personal identifiers prior to inference, extracts Main Form vs. Attachment figures into strict JSON contracts, flags missing mandatory KYC items and exact cross-document variances, and generates standardized officer briefs **strictly locked for human officer sign-off**.

> **Zero Real PII / Zero Secrets:** All `50` onboarding packets were generated strictly synthetically using Python `faker` (`en_IN`, `seed=42`). No real Aadhaar, PAN, phone numbers, bank accounts, passwords, or API keys exist anywhere in this repository.

---

## 2. How We Built It — Step-by-Step Engineering Methodology

### Phase 1 — Synthetic Dataset & Ground Truth Manifest ([`src/generate_synthetic_data.py`](src/generate_synthetic_data.py))
- Generated **50 realistic, PII-free Bengaluru merchant onboarding packets** in both `.json` and readable `.txt` formats inside [`data/synthetic_applications/`](data/synthetic_applications), paired with [`data/ground_truth_manifest.json`](data/ground_truth_manifest.json).
- **32 Clean Packets (`64.0%`):** All 4 documents match cleanly across financial, registration, and KYC fields.
- **18 Defective Packets (`36.0%`):** Intentionally injected with realistic audit discrepancies—annual turnover inflation between the Main Form and Bank Credits, loan amount or tenure drift against the NACH mandate, trailing GSTIN mismatches, two-digit Udyam ID transpositions (`1068` vs. `1086`), missing mandatory KYC items (cancelled cheque, address proof, beneficial ownership), and omitted `[NOT PROVIDED]` numeric fields (`APP_018`, `APP_035`).

### Phase 2 — Machine-Loadable 6-Block Prompt Library & Iterative Refinement ([`prompts/prompt_library.md`](prompts/prompt_library.md), [`src/llm_client.py`](src/llm_client.py))
Every prompt template uses tagged Markdown fenced blocks (`<!-- PROMPT_ID: ... | VERSION: ... -->`), standardized variables (`[APPLICATION_ID]`, `[MERCHANT_ALIAS]`, `[SANITIZED_DOCUMENT_TEXT]`, `[STAGE_2_JSON]`, `[STAGE_3_JSON]`), and all **6 building blocks** (*Role, Task, Context, Constraints, Format, Examples*) parsed directly at runtime by `PromptLibraryLoader`:
- **9 Modular Components + Stage Prompts:** Applicant Info, GST Certificate, Bank Statement, NACH Mandate, Business Registration, Completeness Checking, Cross-Document Comparison, Mismatch Identification, and Final Officer Summary Generation.
- **Iterative Evolution (`deterministic_python_fallback` Evaluation, NOT Live LLM):** Replaying the 3 prompt contract rules offline via Python fallback showed `v1.0` (`18/30 = 60.0%`; coerced absent `[NOT PROVIDED]` tenure to `0`) → `v1.1` (`19/30 = 63.33%`, `0 Wrong`; preserves `null`) → `v1.2` (`30/30 = 100.0%`, `0` Partly Correct, `0` Wrong with separated `main_form` vs. `attachments` and 26-field provenance).

### Phase 3 — Modular LLM Integration & Historical Browser Benchmarks ([`src/model_comparison.py`](src/model_comparison.py), [`evidence/live_browser_runs.json`](evidence/live_browser_runs.json))
- **OpenAI-Compatible LLM Client (`src/llm_client.py`):** Configured via `.env` (see `.env.example`) supporting `--mode auto | llm | deterministic`. Live LLM Stage 2 JSON responses require complete provenance (`source_document`, `source_evidence`, `extraction_status`, `confidence`), evidence-to-input grounding (ungrounded claims are downgraded to `UNVERIFIABLE` / `None`), and strict `validate_stage_2()` passage before entering Stage 3. When API credentials are unavailable offline, `--mode auto` logs a transparent fallback warning (`deterministic_python_fallback`) and evaluation scripts mark API benchmarks as `NOT_EXECUTED_API_UNAVAILABLE`.
- **Historical Live Browser Sessions (`evidence/live_browser_runs.json`):** `4` manual browser sessions separately tested **ChatGPT (`Auto`)** (`13.4 s` on `APP_002–004`, `5.74 s` on `APP_001`) vs. **DeepSeek-R1 (`DeepThink`)** (`25.39 s` on `APP_002–004`, `4.25 s` on `APP_001`), with 8 screenshots archived in [`evidence/screenshots/`](evidence/screenshots).

### Phase 4 — Automated Unit Tests, Benchmark Suite & Documentation ([`tests/`](tests), [`docs/`](docs), [`notes/`](notes), [`report/`](report))
- Built a `24`-test automated `unittest` suite across 5 test files (`test_pii.py`, `test_extraction.py`, `test_validation.py`, `test_pipeline.py`, `test_evaluation.py`).
- Strictly separated **10-run deterministic Python repeatability** (`APP_001`), **4 historical manual browser experiments**, and **10-run live Python LLM API reliability** (`NOT_EXECUTED_API_UNAVAILABLE` without `.env` keys).
- Compiled full architecture, QA, Responsible AI docs ([`docs/`](docs)), bilingual English + Hinglish viva guide ([`notes/VIVA_PREPARATION.md`](notes/VIVA_PREPARATION.md)), and the 3-page monochrome PDF report ([`report/PaySphere_CaseStudy67_Report.pdf`](report/PaySphere_CaseStudy67_Report.pdf)).

---

## 3. How the System Works — 4-Stage Chained Pipeline & Validation Gates

```mermaid
flowchart TD
    S(["Start: Raw Merchant Packet (.txt)"]) --> S1["Stage 1: Anonymised Input Ingestion & PII Scrubbing"]
    S1 --> G1{"Gate 1: Zero Raw Email/Phone/PAN/Aadhaar & 4 Sections?"}
    G1 -- "Fail" --> H1[["Compliance Halt: Fix Scrubbing or Packet"]]
    G1 -- "Pass (Sanitized Payload)" --> S2["Stage 2: Separated JSON Extraction (main_form vs attachments)"]
    S2 --> G2{"Gate 2: Valid Types & Null Preserved?"}
    G2 -- "Fail" --> H2[["Retry / Parse Error Escalation"]]
    G2 -- "Pass (Stage 2 JSON)" --> S3["Stage 3: 9-Item KYC Completeness & 5-Pair Variance Audit"]
    S3 --> G3{"Gate 3: All 5 Pairs Evaluated (MATCH / DISCREPANCY / UNVERIFIABLE)?"}
    G3 -- "Fail" --> H3[["Audit Contract Failure"]]
    G3 -- "Pass (Stage 3 JSON)" --> S4["Stage 4: Officer Summary Brief & Risk Rating"]
    S4 --> G4{"Gate 4: Hard Lock (PENDING_OFFICER_SIGN_OFF) & No Auto-Decision?"}
    G4 -- "Violation" --> H4[["Guardrail Halt: Block Output"]]
    G4 -- "Pass" --> HR[["Human Officer Review & Final Sign-Off"]]
    HR --> E(["End: Audited Lending Decision Logged"])
```

### Stage-by-Stage Walkthrough & Modular Gates
| Stage | Module & Contract | Processing & Logic | Post-Stage Validation Gate |
| :--- | :--- | :--- | :--- |
| **Stage 1** | [`src/pii_scrubber.py`](src/pii_scrubber.py) (`APP_XXX.txt`) | `scrub_pii()` masks names (incl. director/owner/signatory labels), emails, multi-format phones, PAN/Aadhaar, UPI IDs, raw 9–18 digit bank accounts, and IFSC codes while keeping commercial fields. | `verify_pii_gate()` raises `PIIGateError` if any email, phone, PAN, Aadhaar, UPI, or section header check fails. |
| **Stage 2** | [`src/fact_extraction.py`](src/fact_extraction.py) (`Stage1Output`) | `extract_facts()` renders `CHAIN_STAGE_2_EXTRACT`, requires 26-field provenance (`source_document`, `source_evidence`, `extraction_status`, `confidence`), verifies evidence against sanitized text (marking unsupported claims `UNVERIFIABLE` / `None`), or runs `deterministic_python_fallback`. | `validate_stage_2()` rejects missing/invalid keys, types, or missing provenance (`ValidationGateError`) before Stage 3. |
| **Stage 3** | [`src/validation.py`](src/validation.py) (`Stage2Output`) | `run_completeness_and_consistency()` checks mandatory KYC/form fields and verifies 5 pairs (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`) with configurable INR `tolerance_pct`. | `validate_stage_3()` confirms valid check statuses (`MATCH`, `DISCREPANCY_FLAGGED`, `UNVERIFIABLE_MISSING_DATA`) and strict `0%` ID/tenure comparison. |
| **Stage 4** | [`src/pipeline.py`](src/pipeline.py) (`Stage2Output` + `Stage3Output`) | `run_stage_4()` computes deterministic `risk_rating` (`LOW`/`MEDIUM`/`HIGH`), drafts `executive_summary` + officer action items (via `_deterministic_summary()` or optional Stage 4 LLM), and exports JSON, CSVs, and `outputs/officer_notes/` via `format_officer_note()`. | `validate_stage_4()` locks `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited == True`, and halts if `APPROVED`/`REJECTED_BY_AI` appears. |

---

## 4. Key Results, Business Question Answer & Model Comparison

### Core Business Question: *"Which onboarding checks fail most often?"*
Executing `src/pipeline.py --mode auto --prompt-version v1.2` across all **50 synthetic Bengaluru merchant packets** completed in **`80.45 ms`** (`~1.61 ms`/packet under `deterministic_python_fallback`), separating **32 clean packets (`64.0%`)** from **18 defective packets (`36.0%`)** containing **26 total check failures**:

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures | Observed Pattern |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** | Merchants overstated declared Form turnover by `+22%` to `+40%` vs. 12M verified credits. |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** | `8` missing items: `kyc.cancelled_cheque` (3), `kyc.address_proof` (2), `beneficial_owner` (1), `tenure` (1), `turnover` (1). |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate loan amounts differed by `INR 200,000–400,000` from Form request. |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** | Mandate tenures diverged by `12–18 months` from Main Application Form. |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Subtle 2-digit transpositions (`UDYAM-KA-BLR-2019-1068` vs. `1086`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing 2-character mismatch between Main Form and GST Certificate. |

### 30-Case Audit, Deterministic Repeatability & API Evaluation Status
- **30-Case Scored Audit ([`outputs/scored_30_cases.csv`](outputs/scored_30_cases.csv) — Executed via `deterministic_python_fallback`, NOT a live LLM):** Replaying `v1.0` (`18/30 = 60.0%`, `55.49 ms`, `1 Wrong`) → `v1.1` (`19/30 = 63.33%`, `53.55 ms`, `0 Wrong`) → `v1.2` (**`30/30 = 100.0%` via `deterministic_python_fallback`**, `80.45 ms`, `0` Partly Correct, `0` Wrong; `APP_018` absent tenure preserved as `null` / `UNVERIFIABLE_MISSING_DATA`).
- **Automated Unit Tests (`tests/`):** **`24 / 24 PASSED`** covering Gate 1 PII leak blocking, dynamic `PromptLibraryLoader`, grounded mocked HTTP `LLMClient` extraction, missing-provenance / incomplete-schema rejection, field-specific unsupported-evidence `UNVERIFIABLE` downgrading, malformed API envelope handling, cross-document validation gates, and isolated 50-packet batch invariants.
- **Strictly Separated Verification Channels (`APP_001` & Model Comparison):**
  - **1. 10-Run Deterministic Python Repeatability (`APP_001`):** `10/10` schema-valid fallback outputs, `1` unique SHA-256 hash (`91925483212602450f742a2d25b8384a65a06688feee7c2cf6212edd60518cd8`), `1.071 ms` average.
  - **2. 4 Historical Manual Browser Experiments ([`evidence/live_browser_runs.json`](evidence/live_browser_runs.json)):** ChatGPT `Auto` (`13.4 s` on `APP_002–004`; `5.74 s` on `APP_001`) and DeepSeek-R1 `DeepThink` (`25.39 s` on `APP_002–004`; `4.25 s` on `APP_001`), archived with 8 screenshots.
  - **3. 10-Run Live Python LLM API Reliability ([`outputs/reliability_10_runs.csv`](outputs/reliability_10_runs.csv)) & API Comparison ([`outputs/model_comparison.csv`](outputs/model_comparison.csv)):** Both are **`NOT_EXECUTED_API_UNAVAILABLE`** (`0/10` API reliability runs executed) because no `LLM_API_KEY` / `REASONING_API_KEY` is configured in `.env`.

### Historical Live Browser Model Comparison (`evidence/live_browser_runs.json`)

| Criterion | Fast Model: ChatGPT (`Auto`, Free Tier, Think OFF) | Reasoning Model: DeepSeek-R1 (`DeepThink` ON) |
| :--- | :--- | :--- |
| **Accuracy** | **100%** check accuracy (`15/15` cross-checks on 3 tricky cases; `5/5` on `APP_001`). Caught `1068`/`1086` transposition. | **100%** check accuracy (`15/15` cross-checks on 3 tricky cases; `5/5` on `APP_001`). Verified variance math step-by-step (`-22.037% → -22.04%`). |
| **Context Window** | ~32K–128K tokens (Free web tier); fits multi-packet batches cleanly. | ~64K–128K tokens; accommodates packets plus long chain-of-thought traces. |
| **Measured Speed** | **Run 1 (3 cases): `13.4 s`** (`1.9x` faster) \| **Run 3 (`APP_001`): `5.74 s`** | **Run 2 (3 cases): `25.39 s`** (`Thought for 10s`) \| **Run 4 (`APP_001`): `4.25 s`** (`Thought for 1s`) |
| **Cost** | Lower token footprint without reasoning-token multiplier. | Higher output latency/token overhead during extended `DeepThink` traces. |
| **Privacy** | External cloud inference; safe here due to Stage 1 scrubbing (requires ZDR API in production). | External cloud UI needs Stage 1 scrubbing; open-weights R1 supports private VPC self-hosting. |
| **Integration** | Strict JSON; rated `APP_003` as `HIGH` risk (2 mandate discrepancies). | Strict JSON; rated `APP_003` as `MEDIUM` risk (weighted complete KYC). |

**Hybrid Architecture Takeaway:** Because ChatGPT Fast matched DeepSeek-R1's `100%` check accuracy at **`1.9x` faster batch speed** (`13.4 s` vs. `25.39 s`), the optimal production design pairs **deterministic Python** (Stage 1 PII scrubbing, arithmetic variance math, objective `risk_rating` thresholds, and Gate 4 HITL lock) with a **Fast LLM** for unstructured extraction, escalating only ambiguous edge cases to Reasoning R1. This reduces manual officer triage from ~12–15 min/packet to ~3 min/packet (**~75–80% time savings** across 500 packets/month).

---

## 5. Repository Structure & Quickstart Guide

```text
PaySphere-KYC-Prompt-Engineering/
├── .env.example                             # Environment template for LLM_API_KEY / REASONING_API_KEY
├── .gitignore                               # Excludes .env, .venv/, __pycache__/, *.log
├── README.md
├── requirements.txt
├── data/
│   ├── ground_truth_manifest.json             # Exact ground truth & 18 injected error definitions
│   └── synthetic_applications/                # APP_001..APP_050 (.json & .txt)
├── prompts/
│   └── prompt_library.md                      # Tagged machine-loadable templates (v1.0, v1.1, v1.2 + 9 components)
├── src/
│   ├── generate_synthetic_data.py             # Faker-powered dataset generator (seed=42)
│   ├── pii_scrubber.py                        # Stage 1 multi-format PII scrubbing & Gate 1
│   ├── llm_client.py                          # .env loader, PromptLibraryLoader & OpenAI-compatible HTTP client
│   ├── fact_extraction.py                     # Stage 2 extractor (auto | llm | deterministic) + provenance checks
│   ├── validation.py                          # Gates 2–4, numeric/ID checks, tolerance & HITL lock
│   ├── pipeline.py                            # 4-stage orchestrator across all 50 packets
│   ├── model_comparison.py                    # Fast vs reasoning API benchmark + historical browser loader
│   ├── evaluate_benchmark.py                  # 30-case audit, repeatability vs LLM API reliability separation
│   ├── viva_demo.py                           # Interactive live viva demo with dynamic tolerance & mode
│   └── generate_report_pdf.py                 # Monochrome ReportLab PDF compiler (3 pages)
├── tests/
│   ├── test_pii.py                            # Gate 1 leak blocking & multi-format PII masking (4 tests)
│   ├── test_extraction.py                     # PromptLoader, LLM client, provenance & invalid JSON checks (10 tests)
│   ├── test_validation.py                     # Numeric/ID checks, Stage 2 schema, duplicate prov & HITL Gate 4 (6 tests)
│   ├── test_pipeline.py                       # End-to-end 50-packet batch & viva_demo tests (3 tests)
│   └── test_evaluation.py                     # Isolated benchmark CSV/JSON outputs & honest API status (1 test)
├── outputs/
│   ├── all_50_summaries.json                  # Full Stage 1–4 JSON outputs (incl. extraction_method & provenance)
│   ├── completeness_report.csv                # Bulk 50-packet completeness CSV
│   ├── completeness_and_failure_report.csv    # Bulk 50-packet completeness & failure CSV
│   ├── scored_30_cases.csv                    # 30-case ground-truth scoring across v1.0/v1.1/v1.2
│   ├── model_comparison.csv                   # Automated API rows + historical browser rows
│   ├── model_comparison_report.md             # Markdown fast vs reasoning summary report
│   ├── reliability_10_runs.csv                # 10-run LLM API reliability status/metrics CSV
│   ├── validation_metrics.json                # Aggregated metrics, repeatability & API status
│   └── officer_notes/                         # APP_001_note.txt .. APP_050_note.txt
├── evidence/
│   ├── live_browser_runs.json                 # Historical measured timings, chat URLs & outputs (Runs 1–4)
│   └── screenshots/
│       ├── chatgpt_run1_prompt.png
│       ├── chatgpt_run1_3cases.png
│       ├── chatgpt_run3_prompt_and_output.png
│       ├── chatgpt_run3_case01.png
│       ├── deepseek_run2_prompt.png
│       ├── deepseek_run2_3cases.png
│       ├── deepseek_run4_prompt_and_output.png
│       └── deepseek_run4_case01.png
├── docs/
│   ├── PROJECT_AUDIT.md                       # Initial repository gap audit & remediation summary
│   ├── ARCHITECTURE.md                        # System architecture, Mermaid flow & module contracts
│   ├── TESTING_REPORT.md                      # Test suite results & repeatability vs API status
│   ├── RESPONSIBLE_AI.md                      # Privacy, regex vs NER boundary, HITL lock & OCR scope
│   ├── 01_problem_canvas_and_workflow.md      # Problem Canvas & 4-stage workflow
│   ├── 02_validation_and_benchmark.md         # 30-case table, separated reliability log & reflection
│   └── 03_responsible_ai_review.md            # Bias, privacy, HITL justification, Go/No-Go, disclosure
├── notes/
│   ├── VIVA_PREPARATION.md                    # Complete bilingual (English + Hinglish) beginner viva guide
│   ├── AI_Prompt_Engineering_Master_Notes.md  # Complete AI & Prompt Engineering study guide
│   ├── COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md # Start-to-end technical walkthrough & Q&As
│   └── LIVE_VIVA_PLAYBOOK.md                  # Step-by-step live viva presentation & demo playbook
└── report/
    ├── PaySphere_CaseStudy67_Report.md        # 3-page narrative report source
    └── PaySphere_CaseStudy67_Report.pdf       # Monochrome 3-page narrative report
```

### Environment Setup (`.env`) & Execution Modes (`auto`, `llm`, `deterministic`)

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure `.env` (optional — `.env` is git-ignored; never commit real keys):**
```bash
cp .env.example .env
```
Variables supported in `.env` (loaded safely by `src/llm_client.py`):
- `PAYSPHERE_MODE`: Default pipeline mode (`auto`, `llm`, or `deterministic`).
- `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_BASE_URL`, `FAST_MODEL_NAME`: Primary OpenAI-compatible fast extraction endpoint (default `https://api.openai.com/v1`, `gpt-4o-mini`; local `localhost`/`127.0.0.1` Ollama endpoints work without a real cloud key).
- `REASONING_PROVIDER`, `REASONING_API_KEY`, `REASONING_BASE_URL`, `REASONING_MODEL_NAME`: Optional reasoning model endpoint for `src/model_comparison.py` (default `https://api.deepseek.com/v1`, `deepseek-reasoner`).
- `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`: Request timeout and retry/backoff limits.

**Execution Mode Behavior:**
- `--mode auto` *(default)*: Calls the configured live LLM API if credentials exist in `.env`; if credentials are absent, or if an API/schema error occurs offline, falls back cleanly to `deterministic_python_fallback` (`api_status="API_UNAVAILABLE_FALLBACK_USED"` or `"INVALID_LLM_STAGE2_FALLBACK_USED"`).
- `--mode llm`: Strictly requires a configured LLM API and strict Stage 2 schema + 26-field provenance validation; raises `LLMUnavailableError` or `ValidationGateError` if unconfigured or invalid.
- `--mode deterministic`: Bypasses external network calls completely and runs the reproducible `deterministic_python_fallback` extractor offline.

### Quickstart Commands

1. **Run automated unit & integration tests (`24` tests):**
```bash
python3 -m unittest discover -s tests -v
```

2. **Run the 4-stage pipeline, benchmark evaluator, and model comparison:**
```bash
python3 src/pipeline.py --mode auto --prompt-version v1.2
python3 src/evaluate_benchmark.py
python3 src/model_comparison.py
```

3. **Launch the interactive live viva demo (`src/viva_demo.py`):**
Inspect any packet (`APP_001`–`APP_050`), test `--mode auto|llm|deterministic`, view Stage 1 PII scrubbing and provenance, and adjust INR variance tolerance live while GSTIN, Registration ID, and Tenure stay at strict 0% tolerance:
```bash
python3 src/viva_demo.py
python3 src/viva_demo.py --app APP_002 --tolerance 0
python3 src/viva_demo.py --app APP_003 --tolerance 20 --mode auto
python3 src/viva_demo.py --app APP_004 --tolerance 0
```

### Documentation, Study Notes & Viva Prep
- **Bilingual (English + Hinglish) Viva Guide:** [notes/VIVA_PREPARATION.md](notes/VIVA_PREPARATION.md)
- **Architecture & Testing Reports:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md) | [docs/RESPONSIBLE_AI.md](docs/RESPONSIBLE_AI.md)
- **Live Viva Presentation & Demo Playbook:** [notes/LIVE_VIVA_PLAYBOOK.md](notes/LIVE_VIVA_PLAYBOOK.md)
- **Start-to-End Walkthrough & Top 12 Viva Q&As:** [notes/COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md](notes/COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md)
- **AI & Prompt Engineering Master Study Notes:** [notes/AI_Prompt_Engineering_Master_Notes.md](notes/AI_Prompt_Engineering_Master_Notes.md)

---

## 6. Known Limitations, Governance & Mandatory AI-Use Disclosure

- **Explicit Technical Boundaries:**
  - **OCR is NOT implemented:** All pipeline ingestion targets structured plain-text (`.txt`) and JSON (`.json`) inputs; scanned PDFs, photographs, and handwritten documents are unsupported without a Stage 0 OCR layout parser.
  - **Regex vs. NER PII Boundary:** `src/pii_scrubber.py` catches structured contact fields, phones, emails, PAN, Aadhaar, UPI, raw bank accounts, and IFSC codes, while free-text personal names inside unstructured paragraphs require statistical NER in production.
  - **Live API Execution Status:** Without `LLM_API_KEY` / `REASONING_API_KEY` in `.env`, the local batch executes transparently in `deterministic_python_fallback` mode and automated API comparison / 10-run LLM tests record `NOT_EXECUTED_API_UNAVAILABLE` rather than mocking live results.
- **Privacy & Bias Hygiene:** Strictly synthetic `faker` identities (`@example.invalid`, `+91-90000-*`, `29SYNTH*`) with Stage 1 fail-closed `PIIGateError` verification. Arithmetic cross-checks enforce identical objective thresholds across all Bengaluru localities and merchant categories.
- **RBI-Aligned Human-in-the-Loop (HITL) Governance:** AI is strictly prohibited from auto-approving or auto-rejecting lending applications. Stage 4 enforces `approval_status == "PENDING_OFFICER_SIGN_OFF"` across all `50/50` outputs (`validate_stage_4`) so clerical mismatches receive human officer reconciliation rather than automated rejection.
- **Deployment Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (requiring Zero-Data-Retention API or VPC-hosted inference, Stage 0 OCR + NER PII boundary, and mandatory human sign-off); **NO-GO** for autonomous AI credit approval or rejection.
- **Mandatory AI-Use Disclosure:** This study utilized **ChatGPT (OpenAI Free Tier `Auto`)** for Historical Manual Browser Experiments (Runs 1 & 3) and **DeepSeek-R1 (`DeepThink`)** for Historical Manual Browser Experiments (Runs 2 & 4). All Python pipeline code, modular validation gates, synthetic `faker` data generation, `24` unit tests, `50`-case bulk evaluations, `30`-case ground-truth scoring (`deterministic_python_fallback`), and PDF compilation ran locally and were verified in Python, with full-resolution browser screenshots archived in `evidence/screenshots/`.
