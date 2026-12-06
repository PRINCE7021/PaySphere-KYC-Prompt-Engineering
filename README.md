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

### Phase 2 — Reusable 6-Block Prompt Library & Iterative Refinement ([`prompts/prompt_library.md`](prompts/prompt_library.md))
Every prompt template is parameterized with standardized `[placeholders]` (`[APPLICATION_ID]`, `[MERCHANT_ALIAS]`, `[SANITIZED_DOCUMENT_TEXT]`, `[STAGE_2_JSON]`, `[STAGE_3_JSON]`) and structured around all **6 required building blocks**:
1. **Role** | 2. **Context** | 3. **Task** | 4. **Constraints** *(including negative constraints)* | 5. **Examples** *(few-shot anchors)* | 6. **Format** *(strict JSON schema)*

Using **single-variable iterations**, we systematically solved extraction failures:
- **`v1.0` (Baseline):** Flat schema without negative constraints → coerced absent `[NOT PROVIDED]` tenure (`APP_018`) to `0` (`Wrong`) and missed attachment comparisons (`18/30 = 60.0%`).
- **`v1.1` (Negative-Constraint Fix):** Added *"Do not infer, estimate, or default missing figures to 0; output `null` when absent."* → eliminated `0`-coercion hallucinations (`19/30 = 63.33%`, `0 Wrong`).
- **`v1.2` (Separated Namespaces + Cross-Document Contract):** Split extraction into `main_form` vs. `attachments` and enforced all 5 cross-document checks with exact INR, %, and month variances → achieved **`30/30 (100.0%)`**.

### Phase 3 — Live Multi-Model Benchmarking ([`evidence/live_browser_runs.json`](evidence/live_browser_runs.json))
- Evaluated **ChatGPT (`Auto`, Free Tier, Think OFF)** vs. **DeepSeek-R1 (`DeepThink` ON)** live in persistent browser sessions (Temporary Chat OFF so chat history remains verifiable during viva).
- **Runs 1 & 2:** Tested identical Stage 1 PII-scrubbed payloads of 3 tricky defective packets (`APP_002`, `APP_003`, `APP_004`).
- **Runs 3 & 4:** Tested identical Stage 1 PII-scrubbed Case #01 (`APP_001`) to verify schema determinism against local Python.
- Archived all **8 prompt and output screenshots** in [`evidence/screenshots/`](evidence/screenshots).

### Phase 4 — Validation, Reliability & Academic Documentation ([`docs/`](docs), [`notes/`](notes), [`report/`](report))
- Built [`src/evaluate_benchmark.py`](src/evaluate_benchmark.py) to score `30` cases against ground truth, execute `10`-run consistency checks on `APP_001`, and aggregate `50`-case failure statistics.
- Compiled full design documentation ([`docs/`](docs)), concept & viva study notes ([`notes/AI_Prompt_Engineering_Master_Notes.md`](notes/AI_Prompt_Engineering_Master_Notes.md)), and a strictly 3-page monochrome PDF report ([`report/PaySphere_CaseStudy67_Report.pdf`](report/PaySphere_CaseStudy67_Report.pdf)).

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

### Stage-by-Stage Walkthrough & Interface Contracts ([`src/pipeline.py`](src/pipeline.py))
| Stage | Input Contract | Processing & Logic | Post-Stage Validation Gate |
| :--- | :--- | :--- | :--- |
| **Stage 1** | Raw multi-section packet (`APP_XXX.txt`) | `run_stage_1()` masks owner name, email, phone, and tax ref into `[REDACTED_*]` tokens and verifies all 4 sections. | `validate_stage_1()` raises `ValidationGateError` if `EMAIL_PATTERN`, `PHONE_PATTERN`, `PAN_PATTERN`, or `AADHAAR_PATTERN` remains unredacted. |
| **Stage 2** | `sanitized_document_text` | `run_stage_2()` extracts `main_form` declarations separately from `attachments` (`gst_certificate`, `bank_statement_summary`, `business_registration`), keeping absent fields strictly `null`. | `validate_stage_2()` enforces numeric/null typing and confirms both namespaces exist. |
| **Stage 3** | `Stage2Output` JSON | `run_stage_3()` verifies 9 mandatory KYC items and compares 5 pairs (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`), calculating exact INR, %, and month variances. | `validate_stage_3()` confirms all 5 checks carry a valid status (`MATCH`, `DISCREPANCY_FLAGGED`, or `UNVERIFIABLE_MISSING_DATA`). |
| **Stage 4** | `Stage2Output` + `Stage3Output` | `run_stage_4()` calculates deterministic `risk_rating` (`0 issues -> LOW`, `1 -> MEDIUM`, `2+ -> HIGH`), drafts `executive_summary` + `action_items_for_officer`, and writes `outputs/officer_notes/`. | `validate_stage_4()` hard-locks `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited == True`, and halts if `AUTO_APPROVED` / `AUTO_REJECTED` appears. |

---

## 4. Key Results, Business Question Answer & Model Comparison

### Core Business Question: *"Which onboarding checks fail most often?"*
Executing `src/pipeline.py` (`v1.2`) across all **50 synthetic Bengaluru merchant packets** completed in **`21.95 ms`** (`~0.44 ms`/packet), separating **32 clean packets (`64.0%`)** from **18 defective packets (`36.0%`)** containing **26 total check failures**:

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures | Observed Pattern |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** | Merchants overstated declared Form turnover by `+22%` to `+40%` vs. 12M verified credits. |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** | `8` missing items: `kyc.cancelled_cheque` (3), `kyc.address_proof` (2), `beneficial_owner` (1), `tenure` (1), `turnover` (1). |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate loan amounts differed by `INR 200,000–400,000` from Form request. |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** | Mandate tenures diverged by `12–18 months` from Main Application Form. |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Subtle 2-digit transpositions (`UDYAM-KA-BLR-2019-1068` vs. `1086`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing 2-character mismatch between Main Form and GST Certificate. |

### 30-Case Audit & 10-Run Reliability Summary
- **30-Case Scored Audit ([`outputs/scored_30_cases.csv`](outputs/scored_30_cases.csv)):** `v1.0` (`18/30 = 60.0%`, `11 Partly Correct`, `1 Wrong`) → `v1.1` (`19/30 = 63.33%`, `11 Partly Correct`, `0 Wrong`) → `v1.2` (**`30/30 = 100.0%`**, `0 Partly Correct`, `0 Wrong`; `APP_018` absent tenure accurately marked `null` / `UNVERIFIABLE_MISSING_DATA`).
- **10-Run Reliability on Case #01 (`APP_001`):** `8` consecutive local `v1.2` runs (`0.277 ms` avg, identical SHA-256 `b3dbb0f9381b29d2b9fa588a6168d4ec0357a218d60126146fef69640def8a97`) + Live ChatGPT Run 3 (`5.74 s`) + Live DeepSeek-R1 Run 4 (`4.25 s`) = **`10/10 (100%)`** valid JSON, `5/5 MATCH`, `0` hallucinations, and `PENDING_OFFICER_SIGN_OFF`.

### Live Multi-Model Comparison: Fast Model (`ChatGPT`) vs. Reasoning Model (`DeepSeek-R1`)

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
├── README.md
├── requirements.txt
├── data/
│   ├── ground_truth_manifest.json             # Exact ground truth & 18 injected error definitions
│   └── synthetic_applications/                # 50 synthetic Bengaluru packets (.json & .txt)
├── prompts/
│   └── prompt_library.md                      # v1.0, v1.1, v1.2 (all 6 blocks + interface contracts)
├── src/
│   ├── generate_synthetic_data.py             # Faker-powered dataset generator (seed=42)
│   ├── pipeline.py                            # 4-stage pipeline + validation gates + HITL lock
│   ├── evaluate_benchmark.py                  # 30-case audit, 50-case stats, 10-run determinism
│   ├── viva_demo.py                           # Interactive live viva demo with dynamic tolerance
│   └── generate_report_pdf.py                 # Monochrome ReportLab PDF compiler (3 pages)
├── outputs/
│   ├── all_50_summaries.json                  # Full Stage 1–4 JSON outputs for all 50 packets
│   ├── completeness_and_failure_report.csv    # Bulk 50-packet completeness & failure CSV
│   ├── scored_30_cases.csv                    # 30-case ground-truth scoring across v1.0/v1.1/v1.2
│   ├── validation_metrics.json                # Aggregated metrics & business question counts
│   └── officer_notes/                         # 50 individual officer review notes (.txt)
├── evidence/
│   ├── live_browser_runs.json                 # Measured timings, chat URLs & outputs (Runs 1–4)
│   └── screenshots/                           # 8 verified browser screenshots (prompts & JSON outputs)
├── docs/
│   ├── 01_problem_canvas_and_workflow.md      # Problem Canvas + Mermaid.js 4-stage workflow
│   ├── 02_validation_and_benchmark.md         # 30-case table, 10-run log, comparison & reflection
│   └── 03_responsible_ai_review.md            # Bias, privacy, HITL justification, Go/No-Go, disclosure
├── notes/
│   ├── AI_Prompt_Engineering_Master_Notes.md          # Complete AI & Prompt Engineering study guide
│   ├── COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md # Start-to-end technical walkthrough & viva prep guide
│   └── LIVE_VIVA_PLAYBOOK.md                          # Step-by-step live viva presentation & demo playbook
└── report/
    ├── PaySphere_CaseStudy67_Report.md        # 3-page narrative report source
    └── PaySphere_CaseStudy67_Report.pdf       # Monochrome 3-page narrative report
```

### Quickstart Commands

1. **Install dependencies & run the 4-stage pipeline on all 50 packets:**
```bash
pip install -r requirements.txt
python3 src/pipeline.py --prompt-version v1.2
```

2. **Run the 30-case benchmark evaluator & failure aggregation:**
```bash
python3 src/evaluate_benchmark.py
```

3. **Launch the interactive live viva demo (`src/viva_demo.py`):**
Inspect any packet (`APP_001`–`APP_050`), view Stage 1 PII scrubbing and separated JSON extraction, and test dynamic INR tolerance thresholds live while GSTIN, Registration ID, and Tenure remain strictly 0-tolerance:
```bash
# Interactive viva prompt menu
python3 src/viva_demo.py

# Or pass a specific application and INR variance tolerance %
python3 src/viva_demo.py --app APP_002 --tolerance 0
python3 src/viva_demo.py --app APP_003 --tolerance 20
python3 src/viva_demo.py --app APP_004 --tolerance 0
```

### Documentation, Study Notes & Viva Prep
- **Live Viva Presentation & Demo Playbook:** [notes/LIVE_VIVA_PLAYBOOK.md](notes/LIVE_VIVA_PLAYBOOK.md)
- **Start-to-End Walkthrough & Top 12 Viva Q&As:** [notes/COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md](notes/COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md)
- **AI & Prompt Engineering Master Study Notes:** [notes/AI_Prompt_Engineering_Master_Notes.md](notes/AI_Prompt_Engineering_Master_Notes.md)

---

## 6. Responsible AI Governance & Mandatory AI-Use Disclosure

- **Privacy & Bias Hygiene:** Strictly synthetic `faker` identities (`@example.invalid`, `+91-90000-*`, `29SYNTH*`) with Stage 1 regex redaction (`EMAIL`, `PHONE`, `PAN`, `AADHAAR`) prior to external LLM inference. Arithmetic cross-checks enforce identical objective thresholds across all Bengaluru localities and merchant categories.
- **RBI-Aligned Human-in-the-Loop (HITL) Governance:** AI is strictly prohibited from auto-approving or auto-rejecting lending applications. Stage 4 enforces `approval_status == "PENDING_OFFICER_SIGN_OFF"` across all `50/50` outputs (`validate_stage_4`) so clerical mismatches receive human officer reconciliation rather than automated rejection.
- **Deployment Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (requiring Zero-Data-Retention API or VPC-hosted inference, Stage 0 OCR for scanned bank PDFs, and mandatory human sign-off); **NO-GO** for autonomous AI credit approval or rejection.
- **Mandatory AI-Use Disclosure:** This academic project used **Antigravity AI Agent (Gemini)** for Python pipeline scaffolding, synthetic data automation, interactive viva scripting, documentation structuring, and PDF compilation; **ChatGPT (OpenAI Free Tier `Auto`)** for Live Browser Runs 1 & 3; and **DeepSeek-R1 (`DeepThink`)** for Live Browser Runs 2 & 4. All `50` packet evaluations, `30`-case scores, and failure aggregations were verified deterministically in Python.
