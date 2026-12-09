# PaySphere — KYC & Loan Document Summary Assistant

![Python](https://img.shields.io/badge/Python-3.9%2B-111111?style=flat-square)
![Case Study](https://img.shields.io/badge/Case%20Study-No.%2067%20(Variant%20B)-111111?style=flat-square)
![Pipeline](https://img.shields.io/badge/Architecture-4--Stage%20Chained-111111?style=flat-square)
![Live LLMs](https://img.shields.io/badge/Live%20LLMs-ChatGPT%20%7C%20DeepSeek--R1-111111?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-26%2F26%20Passing-111111?style=flat-square)
![Governance](https://img.shields.io/badge/Oversight-Human--in--the--Loop-111111?style=flat-square)

**Student Name:** Prince Singh &nbsp;|&nbsp; **Roll No:** `150096725168` &nbsp;|&nbsp; **Institution:** ITM Skills University  
**Program:** B.Tech CSE (2025–29) — AI & Prompt Engineering (Semester II)  
**Executive 3-Page Report:** [`report/PaySphere_CaseStudy67_Report.pdf`](report/PaySphere_CaseStudy67_Report.pdf)

---

## Quick Orientation — What This Repository Contains

If you want to understand the **entire project from start to finish**, read Sections **1 through 5** below:
1. **[What Was Case Study No. 67 (Variant B)?](#1-what-was-case-study-no-67-variant-b)** — The exact business problem at PaySphere Bengaluru and why manual document checking fails.
2. **[Start-to-End Engineering Journey (Steps 1–6)](#2-start-to-end-engineering-journey-how-we-built-it)** — Everything we built chronologically: synthetic data generation, the 4-stage pipeline, Python security/validation gates, the 6-block prompt library, single-variable bug fixes (`v1.0` -> `v1.1` -> `v1.2`), and live testing on **ChatGPT** & **DeepSeek-R1**.
3. **[Results, Business Answer & Separated Verification Proof](#3-results-business-question-answer--verification-channels)** — Exact findings across all `50` synthetic applications, live `30/30` DeepSeek-R1 + `10/10` ChatGPT benchmarks, `26/26` unit tests, and weighted rubric scores (`2.50 -> 4.80 / 5.00`).
4. **[Interactive Localhost Frontend Web Workbench (`web/`)](#5-interactive-localhost-frontend-demo--screenshots)** — Pure HTML/CSS/JS dashboard on `http://localhost:8080` with live 50-packet inspector, INR tolerance slider, Gate 4 HITL simulator, and custom browser engine.
5. **[Responsible AI Review, Limitations & AI-Use Disclosure](#4-responsible-ai-review-limitations--ai-use-disclosure)** — How privacy, neutrality, and RBI-compliant Human-in-the-Loop governance are enforced, plus honest boundaries.
6. **[Repository Map & How to Run Everything](#6-repository-map--how-to-run-everything)** — Complete annotated file tree and copy-paste commands for launching the localhost web UI and test suite.

---

## 1. What Was Case Study No. 67 (Variant B)?

**PaySphere** is a Bengaluru-based digital lending and merchant payments company processing approximately **500 merchant loan onboarding applications per month**. Every merchant application packet arrives containing **four separate document sections**:

1. **Main Application Form:** What the merchant claims (declared annual turnover, requested loan amount, loan tenure, GSTIN, Udyam/business registration ID, and 4 KYC declarations).
2. **GST Certificate:** Official GSTIN, registered trade name, GST-reported turnover, and registration status (`ACTIVE`).
3. **Bank Statement Summary & NACH Mandate:** Verified 12-month bank credit inflows, repayment mandate loan amount, mandate tenure, and cancelled cheque verification status.
4. **Business Registration Document:** Udyam / Karnataka Shops & Establishment registration ID, entity type, Bengaluru locality, address proof status, and beneficial owner verification.

### Why Manual Review Was Failing PaySphere
Credit officers were reading every packet manually by hand, causing three major operational problems:
- **Slow & Inconsistent Summaries:** Reading 4 sections per file takes an estimated **12–15 minutes per packet** (~100–125 officer hours/month), and handwritten summaries varied heavily from officer to officer.
- **Silent Discrepancies & Subtle Fraud/Clerical Errors:** Merchants frequently overstated Main Form turnover (`+22%` to `+40%`) compared to verified 12-month bank inflows, submitted NACH repayment mandates whose loan amount or tenure disagreed with the Main Form, omitted mandatory KYC documents, or had two-digit transpositions in registration IDs (`1068` vs. `1086`).
- **Privacy Leakage & AI Hallucination Risks:** Pasting raw merchant applications straight into cloud chatbots leaks applicant names, emails, phones, PANs, Aadhaar numbers, and UPI handles — and naive single-prompt AI often guesses missing numbers (turning absent fields into `0`), fails arithmetic percentages, or tries to make unauthorized *"Approved / Rejected"* credit decisions.

### Problem Canvas & Management Question
- **Core Business Question to Answer:** ***"Which onboarding checks fail most often?"***
- **Primary Deliverable Goal:** Design a **privacy-first, 4-stage chained AI + Python verification workflow** that scrubs PII before cloud inference, extracts Main Form figures separately from Attachments, checks completeness and cross-document consistency, and drafts human-locked officer briefs — evaluated against live fast (`ChatGPT`) and reasoning (`DeepSeek-R1`) models, 30 test cases, 10 reliability runs, and a Responsible AI review.

> **Zero Real PII / Zero Committed Secrets:** All `50` packets (`APP_001`–`APP_050`) were generated synthetically using Python `faker` (`en_IN` locale, `seed=42`) with fake domains (`@example.invalid`), test phone ranges (`+91-90000-*`), and synthetic GSTINs (`29SYNTH*`). No `.env` file or secret API key is ever committed to Git.

---

## 2. Start-to-End Engineering Journey (How We Built It)

### Step 1 — Generating 50 Privacy-Safe Merchant Packets & Ground Truth ([`src/generate_synthetic_data.py`](src/generate_synthetic_data.py))
Instead of writing 5 tiny toy examples, we engineered a deterministic dataset generator (`seed=42`) producing **50 realistic Bengaluru merchant applications** across 12 Bengaluru localities (Indiranagar, Koramangala, Whitefield, Jayanagar, Malleshwaram, etc.) and 8 merchant categories:
- **32 Clean Packets (`64.0%`):** All mandatory KYC items are attached/verified, and all financial figures and IDs match across all 4 documents.
- **18 Defective Packets (`36.0%`, `26` Individual Failures):** Intentionally injected with realistic lending anomalies:
  - Turnover inflation between Form vs. Bank 12M Credits (`9` cases, e.g., `APP_002`, `APP_004`, `APP_007`, `APP_022`)
  - Missing mandatory KYC items or omitted `[NOT PROVIDED]` financial fields (`6` cases holding `8` missing fields, e.g., `APP_002` missing cheque, `APP_018` missing loan tenure)
  - Loan amount mismatch vs. NACH mandate (`4` cases, e.g., `APP_003`, `APP_011`, `APP_028`)
  - Loan tenure mismatch vs. NACH mandate (`3` cases, e.g., `APP_003`, `APP_025`)
  - Subtle 2-digit Registration ID transpositions (`2` cases: `APP_004` `1068` vs `1086`; `APP_028` `1476` vs `1467`)
  - Trailing 2-character GSTIN mismatches (`2` cases: `APP_015`, `APP_043`)
- Saved both machine-readable `.json` and human-readable `.txt` packets in [`data/synthetic_applications/`](data/synthetic_applications), plus exact expected figures and error tags inside [`data/ground_truth_manifest.json`](data/ground_truth_manifest.json).

---

### Step 2 — Designing the 4-Stage Chained Pipeline & Python Gates
We deliberately avoided putting everything into one giant prompt. Instead, we built a **4-stage chained workflow** where Python enforces deterministic security, provenance, exact rupee/percentage math, and Human-in-the-Loop rules around every AI step:

```mermaid
flowchart TD
    S(["Start: Raw Merchant Packet (.txt)"]) --> S1["Stage 1: Anonymised Input Ingestion & PII Scrubbing"]
    S1 --> G1{"Gate 1: Zero Raw Email/Phone/PAN/Aadhaar/UPI & 4 Sections?"}
    G1 -- "Fail" --> H1[["Compliance Halt: Raise PIIGateError"]]
    G1 -- "Pass (Sanitized Payload)" --> S2["Stage 2: Separated JSON Extraction (main_form vs attachments)"]
    S2 --> G2{"Gate 2: Strict Types, Null Preserved & 26-Field Evidence?"}
    G2 -- "Fail / Ungrounded" --> H2[["Reject Schema or Downgrade Claim -> UNVERIFIABLE / null"]]
    G2 -- "Pass (Stage 2 JSON)" --> S3["Stage 3: Mandatory KYC Completeness & 5-Pair Cross-Doc Audit"]
    S3 --> G3{"Gate 3: Exact INR, %, Month & ID Matches Verified?"}
    G3 -- "Fail" --> H3[["Audit Contract Failure"]]
    G3 -- "Pass (Stage 3 JSON)" --> S4["Stage 4: Risk Rating & Standardized Officer Brief"]
    S4 --> G4{"Gate 4: Hard Lock (PENDING_OFFICER_SIGN_OFF) & No Auto-Decision?"}
    G4 -- "Violation" --> H4[["Guardrail Halt: Block AI Approval/Rejection Words"]]
    G4 -- "Pass" --> HR[["Human Officer Review & Final Sign-Off"]]
    HR --> E(["End: Audited Lending Record Logged"])
```

#### What Each Stage & Gate Does in Code
| Stage | Code File | Responsibility | Python Gate (`Validation`) |
| :---: | :--- | :--- | :--- |
| **Stage 1** | [`src/pii_scrubber.py`](src/pii_scrubber.py) | Strips owner/director names, emails, phones (multiple formats), PAN, Aadhaar, UPI handles (`...@upi`), raw 9–18 digit bank accounts, and IFSC codes into `[REDACTED_*]` tokens while keeping trade names & GSTINs needed for auditing. | `verify_pii_gate()` fails closed (`PIIGateError`) if any PII pattern leaks or any of the 4 required section headers is missing. |
| **Stage 2** | [`src/fact_extraction.py`](src/fact_extraction.py) + [`src/llm_client.py`](src/llm_client.py) | Extracts `main_form` and `attachments` JSON cleanly. When run with a live LLM, **requires 26-field provenance** (`source_document`, `source_evidence`, `extraction_status`, `confidence`) and verifies that cited evidence actually appears verbatim in the sanitized packet text (downgrading unsupported claims to `UNVERIFIABLE` / `None`). Supports `auto \| llm \| deterministic` modes. | `validate_stage_2()` blocks missing provenance, string placeholders (`"N/A"` inside integers), or broken JSON (`ValidationGateError`) before Stage 3 runs. |
| **Stage 3** | [`src/validation.py`](src/validation.py) | Evaluates completeness across mandatory KYC docs/fields (`cancelled_cheque`, `address_proof`, `beneficial_owner_declaration`, `kyc_declaration`) and checks **5 pairs**: `annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`. INR pairs support dynamic variance tolerance, while IDs and tenure remain strict `0%`. | `validate_stage_3()` verifies every check emits `MATCH`, `DISCREPANCY_FLAGGED`, or `UNVERIFIABLE_MISSING_DATA` with exact arithmetic (`attachment - form`). |
| **Stage 4** | [`src/pipeline.py`](src/pipeline.py) | Computes objective `risk_rating` (`0 issues -> LOW`, `1 -> MEDIUM`, `2+ -> HIGH`) deterministically in Python, drafts standardized executive officer summaries, and writes JSON, CSVs, and `outputs/officer_notes/APP_XXX_note.txt`. | `validate_stage_4()` guarantees `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited == True`, and halts if auto-approval/rejection text appears. |

---

### Step 3 — Building the 6-Block Prompt Library & Paired Sample I/O ([`prompts/prompt_library.md`](prompts/prompt_library.md))
Every prompt is stored in tagged Markdown fenced blocks (`<!-- PROMPT_ID: ... | VERSION: ... -->`) parsed at runtime by `PromptLibraryLoader` — meaning documentation and production code share the **exact same prompts**:
- Includes all **6 Prompt Building Blocks** (*Role, Context, Task, Constraints, Examples, Format*) and `[placeholders]` (`[APPLICATION_ID]`, `[MERCHANT_ALIAS]`, `[SANITIZED_DOCUMENT_TEXT]`, `[STAGE_2_JSON]`, `[STAGE_3_JSON]`).
- Covers chained prompts (`CHAIN_STAGE_2_EXTRACT`, `CHAIN_STAGE_3A_COMPLETENESS`, `CHAIN_STAGE_3B_CROSS_DOC_COMPARE`, `CHAIN_STAGE_4_OFFICER_SUMMARY`), the `UNIFIED_AUDIT_PROMPT` used in live browser evaluations, **9 modular sub-components** (`4.1`–`4.9`), plus **Section 6 complete paired Sample Inputs & Sample JSON Outputs** (`APP_001`, `APP_002`, `APP_004`, `APP_018`).

---

### Step 4 — Iterative Single-Variable Improvements (`v1.0` -> `v1.1` -> `v1.2`)
Using `src/evaluate_benchmark.py` (`deterministic_python_fallback` channel across `APP_001`–`APP_030` — explicitly separate from live LLM runs), we refined the prompt contract **changing only one variable per version**:

1. **`v1.0` Baseline (`18/30 = 60.0%`, `55.49 ms`):** Used a flat JSON schema with no negative constraint on missing data.
   - *Hallucination / Failure Found:* On `APP_018` (`requested_tenure_months` marked `[NOT PROVIDED]`), `v1.0` defaulted absent tenure to `0` months — inventing a false `+18 month` discrepancy (`1 Wrong`), and ignored Attachment vs. Form differences on `11` defective cases (`11 Partly Correct`).
2. **`v1.0 -> v1.1` Single Change — Negative Null Constraint (`19/30 = 63.33%`, `53.55 ms`):** Added the explicit rule *"Do not infer, estimate, or default missing figures to `0`; emit `null` verbatim."*
   - *Result:* `Wrong` dropped from `1` to `0` (`APP_018` moved `Wrong -> Correct` and its tenure check was marked `UNVERIFIABLE_MISSING_DATA`), leaving `11 Partly Correct` due to the flat un-partitioned schema.
3. **`v1.1 -> v1.2` Single Change — Separated `main_form` vs. `attachments` Schema & 26-Field Provenance (`30/30 = 100.0%` fallback, `80.45 ms`):** Separated Form fields from GST/Bank/Mandate/Registration attachments before Stage 3 comparison.
   - *Result:* All 11 `Partly Correct` gaps vanished -> **`30/30 Correct`** in `deterministic_python_fallback`, confirmed also across **`30/30` live cases on DeepSeek-R1** (`APP_001`–`APP_030`).

---

### Step 5 — Live Testing on ChatGPT & DeepSeek-R1 ([`evidence/live_browser_runs.json`](evidence/live_browser_runs.json))
After Stage 1 PII scrubbing removed all sensitive contact info, we pasted the exact `UNIFIED_AUDIT_PROMPT` (`v1.2`) into real web sessions (Temporary Chat OFF, full screenshots saved in [`evidence/screenshots/`](evidence/screenshots)):
- **Side-by-Side Comparison (`Runs 1–4`):** Tested **ChatGPT (`Auto`, Fast Mode, Think OFF)** vs. **DeepSeek-R1 (`DeepThink ON`)** on `APP_002`, `APP_003`, `APP_004` (`Runs 1–2`) and `APP_001` (`Runs 3–4`). Both achieved `100%` check fidelity (`15/15` cross-checks + missing cheque + `1068` vs `1086` transposition), with ChatGPT Fast running **`1.9x` faster** on the 3-packet batch (`13.4 s` vs. `25.39 s`).
- **10-Run Live ChatGPT Reliability (`APP_001`, [`outputs/browser_reliability_10_runs.csv`](outputs/browser_reliability_10_runs.csv)):** Executed **10 separate fresh persistent ChatGPT chats** on `APP_001`. Every run (`10/10`) returned valid JSON with identical `ALL_CHECKS_PASSED` / `LOW` risk / `PENDING_OFFICER_SIGN_OFF` outputs (**`11.64 s` avg**, range `5.74–15.66 s`).
- **Full 30-Case Live DeepSeek-R1 Audit (`APP_001`–`APP_030`, [`outputs/scored_30_cases_live_browser.csv`](outputs/scored_30_cases_live_browser.csv)):** Audited all 30 cases live across `Run 4` (`APP_001`), `Run 2` (`APP_002–004`), and `Batches 1–5` (`APP_005–030`, `13.43–23.0 s` per batch, `7–13 s` thinking). DeepSeek-R1 achieved **`30/30` (`100.0%`)** exact figure/ID extraction, `null` preservation (`APP_018`), completeness checks, `overall_verification_status`, and `PENDING_OFFICER_SIGN_OFF` lock.
- **Key Discovery (`5/30` Risk-Tier Drift -> Hybrid Architecture):** While extraction and discrepancy detection were `30/30` exact on DeepSeek-R1, LLMs varied on subjective risk labeling across `5/30` cases (`APP_003`: ChatGPT=`HIGH` vs DeepSeek=`MEDIUM`; `APP_007`, `APP_011`, `APP_015`, `APP_022`: DeepSeek=`HIGH` vs Python rule=`MEDIUM`). That empirical evidence proved why **Python must own Stage 3 math, Stage 4 risk rules, and Gate 4 HITL locks**, while a **Fast LLM** handles unstructured extraction/summarization (escalating complex anomalies to Reasoning `DeepSeek-R1`).

---

### Step 6 — Offline Execution Modes & 25 Automated Tests ([`tests/`](tests))
When `.env` contains API credentials (`LLM_API_KEY` / `REASONING_API_KEY` or a local Ollama URL), `--mode auto` or `--mode llm` executes real HTTP requests via `src/llm_client.py`. Without paid credentials in this offline repository, `--mode auto` logs an explicit warning and runs `deterministic_python_fallback`, while API benchmark scripts honestly record **`NOT_EXECUTED_API_UNAVAILABLE`** in [`outputs/reliability_10_runs.csv`](outputs/reliability_10_runs.csv) and [`outputs/model_comparison.csv`](outputs/model_comparison.csv). All behaviors — PII leak blocking, malformed JSON rejection, missing-provenance rejection, unsupported-evidence downgrading, dynamic tolerance isolation, frontend web bundle integrity, and archive verification — are tested by **`26 / 26` passing automated unit & integration tests** (`python3 -m unittest discover -s tests -q`).

---

## 3. Results, Business Question Answer & Verification Channels

### Business Question: *"Which onboarding checks fail most often?"*
Running `src/pipeline.py --mode auto --prompt-version v1.2` across all **50 synthetic packets** finished in **`80.45 ms`** (`~1.61 ms`/packet under `deterministic_python_fallback`), identifying **32 clean packets (`64.0%`)** and **18 defective packets (`36.0%`)** with **`26` total check failures**:

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures | Empirical Failure Pattern |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** | Declared turnover exceeded 12M verified bank credits by `+22%` to `+40%`. |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** | `8` missing fields: cancelled cheque (`3`), address proof (`2`), beneficial owner (`1`), tenure/turnover (`2`). |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate loan amounts differed by `INR 200,000–400,000` from Form request. |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** | Mandate repayment durations drifted `12–18 months` from Main Application Form. |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Subtle 2-digit transpositions (`1068`/`1086` in `APP_004`; `1476`/`1467` in `APP_028`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing 2-character mismatch between Form GSTIN and GST Certificate (`APP_015`, `043`). |

**Executive Takeaway:** Over half (**`57.7%`**) of all failures come from **#1 Annual Turnover Inflation** and **#2 Missing Mandatory KYC Uploads (led by cancelled cheques)**.

---

### All Four Verification Channels (Strictly Separated Metrics)
We never mix deterministic code repeatability with live browser chats or unexecuted Python HTTP API calls:

| Channel | Scope & Model | Status | Measured Result | Artifact |
| :--- | :--- | :---: | :--- | :--- |
| **1. Python Code Repeatability** | `APP_001` × `10` deterministic fallback runs | **EXECUTED** | `10/10` identical schemas; `1` SHA-256 (`91925483...8cd8`); `1.071 ms` avg | [`outputs/validation_metrics.json`](outputs/validation_metrics.json) |
| **2. Live ChatGPT Web Reliability** | `APP_001` × `10` fresh chats (`Auto`, Think OFF) | **EXECUTED (Live)** | `10/10` valid JSON & `ALL_CHECKS_PASSED` / `LOW` / `PENDING_OFFICER_SIGN_OFF`; **`11.64 s` avg** | [`outputs/browser_reliability_10_runs.csv`](outputs/browser_reliability_10_runs.csv) |
| **3. Live DeepSeek-R1 30-Case Audit** | `APP_001`–`APP_030` (`DeepThink ON`) | **EXECUTED (Live)** | **`30/30` (`100%`)** extraction, `null` & verdict match; `25/30` risk-tier match | [`outputs/scored_30_cases_live_browser.csv`](outputs/scored_30_cases_live_browser.csv) |
| **4. Python `.env` HTTP API Scripts** | Automated `gpt-4o-mini` & `deepseek-reasoner` | **`NOT_EXECUTED_API_UNAVAILABLE`** | `0` API calls made offline (no `.env` keys committed; unfabricated) | [`outputs/reliability_10_runs.csv`](outputs/reliability_10_runs.csv), [`outputs/model_comparison.csv`](outputs/model_comparison.csv) |

---

### Fast vs. Reasoning Model Comparison (`ChatGPT` vs. `DeepSeek-R1`)
| Criterion | Fast Model: **ChatGPT (`Auto`, Free Tier, Think OFF)** | Reasoning Model: **DeepSeek-R1 (`DeepThink ON`)** |
| :--- | :--- | :--- |
| **Accuracy** | `100%` paired accuracy (`APP_001–004`) + **`10/10` consistent `APP_001` runs** | **`100%` (`30/30`) extraction, `null` & status fidelity (`APP_001–030`)** |
| **Context Window** | ~32K–128K tokens (Free web tier); fits batches smoothly | ~64K–128K tokens; accommodates 5–6 packet batches + reasoning trace |
| **Measured Speed** | **3-case batch: `13.4 s`** (`1.9x` faster) \| **10-run avg: `11.64 s`** | **3-case batch: `25.39 s`** (`10s` think) \| **5–6 case batches: `13.43–23.0 s`** |
| **Cost & Tokens** | Free web tier / low API token cost without thinking multiplier | Free web tier / higher reasoning-token output latency and overhead |
| **Privacy** | Cloud UI needs Stage 1 scrubbing (enterprise ZDR API required) | Cloud UI needs Stage 1 scrubbing; open-weights supports private VPC |
| **Integration** | Clean JSON; `10/10` identical `APP_001` verdicts; `APP_003` -> `HIGH` risk | Clean JSON; `5/30` subjective risk-tier variance -> Python owns risk rules |

---

### Weighted Solution Evaluation Rubric (`2.50 / 5.00` -> `4.80 / 5.00`) & Productivity
| Rubric Criterion | Weight | Manual Baseline | `v1.2` Assistant | Scoring Basis & Observed Evidence |
| :--- | :---: | :---: | :---: | :--- |
| **C1. Fact Extraction & Null-Handling** | `20%` | `2.0 / 5.0` | **`5.0 / 5.0`** | Prevents `APP_018` `0`-coercion; 26-field provenance verified |
| **C2. Mismatch & ID Transposition Recall** | `25%` | `2.0 / 5.0` | **`5.0 / 5.0`** | Flags all `26` failures (`1068`/`1086`, `1476`/`1467`) — `30/30` fallback & DeepSeek-R1 |
| **C3. Privacy & PII Protection Boundary** | `20%` | `2.5 / 5.0` | **`4.6 / 5.0`** | Gate 1 `PIIGateError` fail-closed (`-0.4`: regex requires NER for free-form text) |
| **C4. Output Standardization & Audit Trail** | `20%` | `2.5 / 5.0` | **`5.0 / 5.0`** | JSON contracts, CSV reports, `prompt_library.md` sample I/O & 50 officer briefs |
| **C5. HITL Governance & Production Readiness** | `15%` | `4.0 / 5.0` | **`4.2 / 5.0`** | `50/50` `PENDING_OFFICER_SIGN_OFF` lock + `10/10` live ChatGPT (`-0.8`: no Stage 0 OCR / offline API) |
| **Weighted Total Score** | **`100%`** | **`2.50 / 5.00`** | **`4.80 / 5.00`** | **+2.30-point (`+92%`) improvement** |

- **Time Impact (`500 Packets/Month`):** Manual reading takes an **estimated ~12–15 min/packet** (~100–125 officer hours/month). With automated extraction and discrepancy checks (`80.45 ms` measured across 50 packets in Python fallback; `11.64 s` avg ChatGPT `APP_001` / `13.43–25.39 s` DeepSeek-R1 batches), officer review focuses on pre-flagged items (**~3 min estimated/packet** ≈ ~25 hrs/month, **~75–80% estimated time savings**). *(System execution timings are measured; human reading durations are operational domain estimates.)*

---

## 4. Responsible AI Review, Limitations & AI-Use Disclosure

- **Bias & Fairness:** Checks use identical arithmetic variance thresholds across all 12 Bengaluru localities and 8 business categories; the **Localhost Frontend Web Workbench (`http://localhost:8080`)** (and optional CLI `src/viva_demo.py`) lets examiners adjust INR variance tolerance live (`0%–50%`) while tenure, GSTIN, and Registration ID stay fixed at strict `0%`.
- **Privacy & Secrets Hygiene:** Zero real applicant data and zero committed `.env` secrets (`PIIGateError` blocks leaks before external prompts).
- **Mandatory Human-in-the-Loop (`HITL`) Governance:** Under RBI Digital Lending compliance, credit approval/rejection stays with human officers. Every packet outputs `"approval_status": "PENDING_OFFICER_SIGN_OFF"` and `"ai_decision_prohibited": true` (`50/50`), ensuring clerical discrepancies like `APP_004` receive human merchant follow-up.
- **Known Technical Limitations:**
  - *No OCR:* Pipeline expects digital `.txt`/`.json` inputs; scanned PDFs or photos require adding an upstream Stage 0 OCR layout parser.
  - *Regex vs. NER PII:* `src/pii_scrubber.py` catches structured contact labels and formatted IDs (PAN, Aadhaar, UPI, phone, email, IFSC, bank accounts); production unstructured text requires statistical NER.
  - *Offline Python APIs:* `.env` HTTP API scripts stay cleanly at `NOT_EXECUTED_API_UNAVAILABLE` until credentials are supplied locally.
- **Deployment Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (requiring Zero-Data-Retention API or self-hosted VPC model, Stage 0 OCR + NER PII boundary, and mandatory officer sign-off); **NO-GO** for autonomous AI credit approval or rejection.
- **Mandatory AI-Use Disclosure:** Live LLM evaluations were performed strictly using free-tier **ChatGPT (OpenAI `Auto`, Think OFF)** (`10` fresh-chat `APP_001` runs + paired Runs 1 & 3) and **DeepSeek-R1 (`DeepThink ON`)** (`30` live cases `APP_001`–`APP_030` across Run 4, Run 2 & Batches 1–5) on Stage 1 PII-scrubbed inputs. All Python pipeline modules, synthetic `faker` generation, `26` unit tests, CSV/JSON metrics, frontend web bundle generation, and the 3-page PDF ran locally in Python, with full screenshots archived in [`evidence/screenshots/`](evidence/screenshots).

---

## 5. Interactive Localhost Frontend Demo & Screenshots

To present the entire 4-stage pipeline visually in the browser during viva (zero backend server dependencies — pure HTML/CSS/JS running on `http://localhost:8080`), launch:

```bash
python3 -m http.server 8080 --directory web
# Then open http://localhost:8080 in your browser
```

### What You Can Demonstrate Live in the Frontend Web App (`web/`)
1. **Tab 1 — 4-Stage Pipeline Inspector (All 50 Packets):**
   - Filter packets (`All (50)`, `Viva Spotlight`, `Flagged (18)`, `Clean (32)`) and inspect Stage 1 redacted PII chips + highlighted `[REDACTED_*]` text, Stage 2 separated `main_form` vs. `attachments` + `26`-field provenance, Stage 3 5-pair discrepancy table, and Stage 4 Officer Brief.
   - **Live INR Tolerance Slider (`0%–50%`):** Slide to `30%` on `APP_004` to watch Annual Turnover switch to `MATCH_WITHIN_30%_TOLERANCE` while Business Reg ID (`1068` vs `1086`) stays **`DISCREPANCY_FLAGGED` (Strict 0% Locked)**.
   - **Prompt Version Toggle (`v1.2` vs `v1.0 Null-Bug`):** Inspect `APP_018` and toggle `v1.0` to demonstrate how omitting the negative constraint turns missing tenure into `0 months (v1.0 BUG)`, then switch back to `v1.2` (`null` safety).
   - **Gate 4 HITL Guardrail Simulator:** Click *Simulate AI Auto-Approve* or *Auto-Reject* to trigger the live `ValidationGateError` block proving autonomous decisions are prohibited.
2. **Tab 2 — Live Browser Custom Packet Sandbox:** Paste any 4-section application or load a leak/missing-section preset to execute Stage 1 regex PII scrubbing, Gate 1 validation, Stage 3 math checks, and HITL output entirely client-side.
3. **Tab 3 — Business Findings, Live LLMs & Rubric Dashboard:** Visual failure-ranking charts, the 4 strictly separated verification channels, ChatGPT vs. DeepSeek-R1 table, and the `2.50 -> 4.80/5.00` weighted rubric.

### Localhost Frontend Screenshots

![PaySphere Localhost 4-Stage Inspector (`APP_004` at 30% INR Tolerance)](evidence/screenshots/localhost_demo_inspector.png)

![PaySphere Localhost Business Findings, Separated Channels & Rubric Dashboard](evidence/screenshots/localhost_demo_analytics.png)

---

## 6. Repository Map & How to Run Everything

```text
PaySphere-KYC-Prompt-Engineering/
├── .env.example                             # Template for LLM_API_KEY / REASONING_API_KEY (never commit .env)
├── .gitignore                               # Ignores .env, .venv/, __pycache__/, *.log
├── README.md                                # Complete start-to-end guide & project overview
├── requirements.txt                         # faker, pypdf, reportlab
├── data/
│   ├── ground_truth_manifest.json             # Ground truth & 18 injected error definitions across 50 packets
│   └── synthetic_applications/                # APP_001..APP_050 (.json and .txt)
├── prompts/
│   └── prompt_library.md                      # 6-block tagged prompts (v1.0/v1.1/v1.2), 9 components & Sample I/O
├── src/
│   ├── generate_synthetic_data.py             # Faker Bengaluru merchant generator (seed=42)
│   ├── pii_scrubber.py                        # Stage 1 multi-format PII scrubbing & Gate 1
│   ├── llm_client.py                          # .env loader, PromptLibraryLoader & OpenAI-compatible HTTP client
│   ├── fact_extraction.py                     # Stage 2 extractor (auto | llm | deterministic) + 26-field provenance
│   ├── validation.py                          # Gates 2–4, numeric/ID normalization, tolerance & HITL lock
│   ├── pipeline.py                            # 4-stage orchestrator across all 50 applications
│   ├── model_comparison.py                    # Fast vs reasoning API runner + baseline browser loader
│   ├── evaluate_benchmark.py                  # 30-case scoring + repeatability vs LLM API status separation
│   ├── viva_demo.py                           # Optional CLI viva demo with live tolerance & mode toggles
│   ├── build_web_bundle.py                    # Exports verified metrics & 50 packets into web/data/demo_bundle.json
│   └── generate_report_pdf.py                 # Strictly 3-page monochrome ReportLab PDF compiler
├── web/                                       # Pure-frontend localhost workbench (http://localhost:8080)
│   ├── index.html                             # 3-tab interactive KYC inspector, custom tester & analytics UI
│   ├── styles.css                             # Monochrome & status-coded enterprise workbench stylesheet
│   ├── app.js                                 # Client-side tolerance slider, v1.0 bug sim, HITL lock & live engine
│   └── data/
│       └── demo_bundle.json                   # Bundled 50 scrubbed packets, provenance, metrics & rubric
├── tests/                                     # 26 passing unit & integration tests (unittest)
│   ├── test_pii.py                            # Gate 1 PII leak & masking checks (4 tests)
│   ├── test_extraction.py                     # PromptLoader, LLM client, provenance & invalid JSON checks (10 tests)
│   ├── test_validation.py                     # Stage 2 schema, ID normalization & HITL Gate 4 checks (6 tests)
│   ├── test_pipeline.py                       # End-to-end 50-packet & viva_demo checks (3 tests)
│   └── test_evaluation.py                     # Benchmark CSVs, browser archives & frontend web bundle checks (3 tests)
├── outputs/
│   ├── all_50_summaries.json                  # Full Stage 1–4 JSON outputs for APP_001..APP_050
│   ├── completeness_report.csv                # 50-packet completeness CSV
│   ├── completeness_and_failure_report.csv    # 50-packet completeness & cross-doc failure CSV
│   ├── scored_30_cases.csv                    # 30-case deterministic fallback audit across v1.0/v1.1/v1.2
│   ├── scored_30_cases_live_browser.csv       # 30-case live DeepSeek-R1 browser evaluation (APP_001–APP_030)
│   ├── browser_reliability_10_runs.csv        # 10-run live ChatGPT fresh-chat APP_001 reliability log
│   ├── reliability_10_runs.csv                # Python HTTP API 10-run status (NOT_EXECUTED_API_UNAVAILABLE offline)
│   ├── model_comparison.csv                   # Automated API status + baseline browser rows
│   ├── model_comparison_report.md             # Markdown Fast vs Reasoning comparison report
│   ├── validation_metrics.json                # Aggregated metrics, SHA-256 repeatability & API status
│   └── officer_notes/                         # APP_001_note.txt .. APP_050_note.txt
├── evidence/
│   ├── live_browser_runs.json                 # Complete ChatGPT (10 runs) & DeepSeek-R1 (30 cases) evidence
│   └── screenshots/                           # 12 PNGs (ChatGPT, DeepSeek-R1 & localhost frontend workbench)
├── docs/
│   ├── 01_problem_canvas_and_workflow.md      # Problem Canvas & Mermaid workflow diagram
│   ├── 02_validation_and_benchmark.md         # 30-case audit table, 4 channels, rubric & reflection
│   ├── 03_responsible_ai_review.md            # Bias, privacy, HITL justification, Go/No-Go & disclosure
│   ├── ARCHITECTURE.md                        # Deep technical system & data-contract reference
│   ├── TESTING_REPORT.md                      # Complete QA & 25-test report
│   ├── RESPONSIBLE_AI.md                      # Detailed Responsible AI & governance policy
│   └── PROJECT_AUDIT.md                       # Engineering gap audit & remediation record
├── notes/
│   ├── VIVA_PREPARATION.md                    # Bilingual (English + Hinglish) beginner viva Q&A guide
│   ├── LIVE_VIVA_PLAYBOOK.md                  # Step-by-step live demo walkthrough script
│   ├── COMPLETE_PROJECT_WALKTHROUGH_AND_VIVA_GUIDE.md
│   └── AI_Prompt_Engineering_Master_Notes.md
└── report/
    ├── PaySphere_CaseStudy67_Report.md        # Markdown source synced 1:1 with the PDF
    └── PaySphere_CaseStudy67_Report.pdf       # Final 3-page monochrome academic submission PDF
```

### Quickstart Commands & Viva Demo

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Optional `.env` setup for live HTTP LLM execution (`--mode auto | llm | deterministic`):**
```bash
cp .env.example .env
# Populate LLM_API_KEY / REASONING_API_KEY locally if desired (.env is git-ignored; never commit real keys)
```

3. **Run all `26` automated unit & integration tests:**
```bash
python3 -m unittest discover -s tests -q
```

4. **Run the full 50-packet pipeline, benchmark evaluator, model comparison, web bundle & PDF compiler:**
```bash
python3 src/pipeline.py --mode auto --prompt-version v1.2
python3 src/evaluate_benchmark.py
python3 src/model_comparison.py
python3 src/build_web_bundle.py
python3 src/generate_report_pdf.py
```

5. **Launch the Localhost Frontend Web Demo (`http://localhost:8080`):**
Inspect all `50` packets, adjust the interactive INR variance tolerance slider while tenure and legal IDs stay locked at `0%`, test `v1.0` vs. `v1.2`, test Gate 4 HITL guardrails, and run custom packets in the browser:
```bash
python3 -m http.server 8080 --directory web
# Open http://localhost:8080
```
*(Optional CLI alternative: `python3 src/viva_demo.py --app APP_004 --tolerance 30`)*
