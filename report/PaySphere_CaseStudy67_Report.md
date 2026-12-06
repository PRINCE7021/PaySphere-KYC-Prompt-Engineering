# PaySphere (Bengaluru) — KYC & Loan Document Summary Assistant

**Student Name:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE — AI and Prompt Engineering (Case Study No. 67, Variant B)  
**Date:** December 6, 2026 | **Repository:** `PRINCE7021/PaySphere-KYC-Prompt-Engineering`

---

## Page 1 — What the Project Is & How We Built It

### 1. Introduction & Business Problem (What & Why)
PaySphere is a digital lending and merchant payments platform operating in Bengaluru, onboarding approximately **500 merchant loan applications every month**. Each onboarding packet contains four distinct documents: a **Main Application Form**, a **GST Certificate**, a **Bank Statement Summary & NACH Mandate**, and a **Business Registration Document** (Udyam / Karnataka Shops & Establishment).

Today, credit onboarding officers inspect these long multi-section packets manually by hand. This creates three severe operational problems:
1. **Inconsistent Summaries & Slow Turnaround:** Every officer formats review notes differently and spends roughly 12–15 minutes per packet just reading and cross-checking baseline numbers.
2. **Silent Cross-Document Discrepancies:** Merchants frequently declare higher annual turnover on the Main Form than appears in 12-month verified bank credits, or submit NACH mandates whose loan amounts and tenures diverge from the Main Form—or contain subtle two-digit transpositions in Udyam/GST identifiers.
3. **Lack of Auditable AI Governance:** Ad-hoc AI usage leaves no verifiable record of how figures were checked and risks exposing raw personal identifiers (PII) or delegating lending decisions to probabilistic models.

To solve this, we designed and engineered a **privacy-first, 4-stage chained KYC & Loan Document Summary Assistant** that extracts facts, flags missing mandatory KYC documents, quantifies cross-document variances down to the rupee and percentage, and generates standardized officer review briefs—while strictly locking every application for **human officer sign-off**.

---

### 2. End-to-End Methodology (How We Built It — Step-by-Step)

#### Phase A — Synthetic Data & Ground Truth Creation (`src/generate_synthetic_data.py`)
Because real customer PII, Aadhaar/PAN records, bank accounts, or secrets must never touch external AI tools or version control, we built a reproducible Python `faker` (`en_IN`, `seed=42`) generator producing **50 synthetic Bengaluru merchant packets** in both `.json` and `.txt` formats (`data/synthetic_applications/APP_001`–`APP_050`), paired with `data/ground_truth_manifest.json`.
- **32 Clean Packets (64.0%):** All four documents align across turnover, loan amount, tenure, GSTIN, registration ID, and mandatory KYC checklists.
- **18 Defective Packets (36.0%):** Intentionally injected with realistic audit failures—turnover inflation between the Main Form and Bank Credits, loan amount or tenure drift against the NACH mandate, trailing GSTIN mismatches, two-digit Udyam ID transpositions (`1068` vs `1086`), missing KYC proofs (cancelled cheque, address proof, beneficial ownership), and absent `[NOT PROVIDED]` numeric fields (`APP_018`, `APP_035`).

#### Phase B — Modular 4-Stage Chained Pipeline (`src/pipeline.py`, `src/pii_scrubber.py`, `src/llm_client.py`, `src/fact_extraction.py`, `src/validation.py`)
Rather than relying on one fragile monolithic prompt, verification uses modular stages joined by strict JSON interface contracts, field-level provenance, and programmatic gates (`verify_pii_gate` and `validate_stage_2`–`validate_stage_4`):

```text
[Raw Packet (.txt)]
   │
   ▼  Stage 1: PII Scrubbing Boundary  ──▶ Gate 1 (Zero raw emails/phones/PANs; 4 sections present)
[Sanitized Text]
   │
   ▼  Stage 2: Fact Extraction JSON    ──▶ Gate 2 (Separated main_form vs attachments; null preserved)
[Structured Facts JSON]
   │
   ▼  Stage 3: 9-KYC & 5-Pair Audit    ──▶ Gate 3 (Exact INR, pct, month variance; all 5 pairs checked)
[Discrepancy & Completeness JSON]
   │
   ▼  Stage 4: Officer Summary Brief   ──▶ Gate 4 (Hard Lock: approval_status == "PENDING_OFFICER_SIGN_OFF")
[Officer Note + Human Sign-Off]
```

- **Stage 1 (`src/pii_scrubber.py`):** Masks applicant/director/signatory names, `.invalid` emails, multi-format phones, PAN/Aadhaar patterns, UPI handles, raw bank accounts, and IFSC codes into `[REDACTED_*]` tokens before any extraction model sees the text.
- **Stage 2 (`src/fact_extraction.py` + `src/llm_client.py`):** Renders `v1.0`/`v1.1`/`v1.2` prompts from `prompts/prompt_library.md`, calls `.env`-configured OpenAI-compatible endpoints (`llm_api`) or `deterministic_python_fallback`, enforces 26-field provenance (`source_document`, `source_evidence`, `extraction_status`, `confidence`) & strict `validate_stage_2()`, and downgrades ungrounded claims to `UNVERIFIABLE` / `None`.
- **Stage 3 (`src/validation.py`):** Verifies mandatory KYC/form items and checks `annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, and `registration_id` (`MATCH` vs. `DISCREPANCY_FLAGGED` vs. `UNVERIFIABLE_MISSING_DATA`) with configurable INR tolerance and strict `0%` ID/tenure comparison.
- **Stage 4 (`src/pipeline.py` & Gate 4):** Generates an objective risk summary (`LOW`, `MEDIUM`, `HIGH`) and enforces `approval_status: "PENDING_OFFICER_SIGN_OFF"`, halting execution if any prohibited disposition (`APPROVED`, `AUTO_APPROVED`, `AUTO_REJECTED`) appears.

#### Phase C — Prompt Engineering Evolution (`prompts/prompt_library.md`)
We engineered 9 component templates and versioned stage prompts wrapped in tagged Markdown blocks parsed at runtime by `PromptLibraryLoader`, built with `{VARIABLE}` injection and all **6 building blocks** (*Role, Context, Task, Constraints, Examples, Format*), evolved through single-variable iterations (v1.0 -> v1.1 -> v1.2).

#### Problem Canvas Summary

| Canvas Dimension | PaySphere Bengaluru Specification (Variant B) |
| :--- | :--- |
| **User** | Bengaluru KYC & Credit Onboarding Officers handling ~500 merchant loan packets/month. |
| **Input** | Synthetic 4-section packets (Main Application Form, GST Certificate, Bank Statement & NACH Mandate, Business Registration Doc). |
| **Output** | Validated JSON summaries (`all_50_summaries.json`), failure audit CSV, and 50 HITL-locked officer review notes. |
| **Pain Point** | Slow manual reading (12–15 min/packet), ad-hoc note formats, missed KYC items, and undetected Form-vs-Attachment drift. |
| **Success Measure** | 100% mismatch flagging across all 5 pairs, 100% JSON schema determinism, and 0 AI auto-decisions. |
| **Key Risks** | Cloud PII leaks, missing-value coercion to `0`, missed 2-digit registration transpositions, and officer automation bias. |

---

## Page 2 — Live Multi-Model Testing & Core Business Findings

### 3. Live Web Browser Evaluation & Automated Model Comparison (`src/model_comparison.py`)
To benchmark real-world LLMs without exposing raw identifiers, we passed packets through **Stage 1 PII scrubbing**, then ran **controlled live browser evaluations** (`evidence/live_browser_runs.json`, Temporary Chat OFF, archived in `evidence/screenshots/`), alongside automated `.env` API comparison support (`gpt-4o-mini` vs. `deepseek-reasoner`, logged as `NOT_EXECUTED_API_UNAVAILABLE` offline):
- **Paired Comparison & 10-Run ChatGPT Reliability:** ChatGPT (`Auto`, Fast Mode, Think OFF) and DeepSeek-R1 (`DeepThink` ON) audited `APP_002–004` and `APP_001` head-to-head (`Runs 1–4`), and ChatGPT completed **10 fresh persistent conversations on `APP_001`** (`11.64 s` avg, `5.74–15.66 s`, `outputs/browser_reliability_10_runs.csv`).
- **Full 30-Case Live DeepSeek-R1 Audit:** DeepSeek-R1 audited all **`30` cases (`APP_001`–`APP_030`)** live across Run 4, Run 2, and Batches 1–5 (`outputs/scored_30_cases_live_browser.csv`), matching `30/30` (`100.0%`) extraction, `null` preservation (`APP_018`), and verification statuses (`25/30` risk-tier agreement).

| Evaluation Criterion | Fast Model: ChatGPT (`Auto`, Free Tier, Think OFF) | Reasoning Model: DeepSeek-R1 (`DeepThink` ON) |
| :--- | :--- | :--- |
| **Accuracy & Coverage** | **100%** paired check detection (`15/15` on `APP_002–004`; `5/5` on `APP_001`) + **`10/10` `APP_001` reliability runs**. | **100% check & status fidelity across all `30/30` live cases** (`APP_001–030`), catching `1476`/`1467` & GSTIN mismatches and `APP_018` `null`. |
| **Context Window** | ~32K–128K tokens (Free web tier); cleanly handled the ~9.3 KB 3-packet batch. | ~64K–128K tokens; comfortably accommodates 5–6 packet batches plus extended chain-of-thought reasoning traces. |
| **Measured Speed** | **Run 1 (3 cases): `13.4 s`** (1.9x faster) \| **10-Run `APP_001` Avg: `11.64 s`** (`5.74–15.66 s`) | **Run 2 (3 cases): `25.39 s`** (`10s` think) \| **Run 4 (`APP_001`): `4.25 s`** \| **Batches 1–5: `13.43–23.0 s`** |
| **Cost** | Lower token cost without multi-step reasoning-token overhead. | Higher output token latency/cost when `DeepThink` generates long reasoning traces. |
| **Privacy** | Cloud web/API inference; safe only when paired with Stage 1 PII scrubbing (requires ZDR enterprise API for production). | Cloud UI requires Stage 1 scrubbing; open-weights R1 allows private VPC self-hosting inside PaySphere infrastructure. |
| **Integration** | Strict JSON with zero preamble; rated `APP_003` as `HIGH` risk; `10/10` identical `APP_001` verdicts. | Strict JSON with zero preamble; matched Python `risk_rating` on `25/30` cases with `5` subjective divergences (`APP_003`, `007`, `011`, `015`, `022`). |

**Final Architecture Choice — Hybrid Deterministic Python + Fast LLM:** On structured `v1.2` prompts, ChatGPT Fast matched DeepSeek-R1's `100%` check accuracy while running **1.9x faster** on multi-packet batches (`13.4s` vs `25.39s`). In production, **deterministic Python** enforces Stage 1 PII scrubbing, arithmetic variance math, objective `risk_rating` rules (`0 -> LOW`, `1 -> MEDIUM`, `2+ -> HIGH`), and the HITL lock, while a **Fast LLM** handles unstructured extraction/summarization—escalating only ambiguous edge cases to Reasoning R1.

---

### 4. Core Business Question & 50-Case Execution Results
Running `src/pipeline.py --mode auto --prompt-version v1.2` across all 50 synthetic packets completed in **`80.45 ms`** (`~1.61 ms`/packet under `deterministic_python_fallback`), cleanly separating **32 passed packets (64.0%)** from **18 flagged/incomplete packets (36.0%)** containing **26 individual check failures**, with **50/50** locked to `PENDING_OFFICER_SIGN_OFF`.

Directly answering PaySphere's core business question — ***"Which onboarding checks fail most often?"***:

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures | Empirical Pattern Observed |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** | Merchants overstated declared Form turnover by +22% to +40% above 12M verified bank credits. |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** | 8 missing items total: cancelled cheque (3), address proof (2), beneficial owner (1), tenure (1), turnover (1). |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate amounts drifted by INR 200,000–400,000 from the Main Application Form. |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** | Mandate loan tenures diverged by 12–18 months from the Form request (`APP_003`, `025`, `047`). |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Trailing 2-digit transpositions (`UDYAM-KA-BLR-2019-1068` vs `1086`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing two-character discrepancies between Main Form and GST Certificate (`APP_015`, `043`). |

**Key Operational Takeaways for PaySphere:** Over half (**57.7%**) of all onboarding failures stem from just two checks: **Annual Turnover inflation against verified bank credits** and **incomplete KYC uploads (especially missing cancelled cheques)**. Flagging these automatically at intake prevents downstream underwriting rework.

---

## Page 3 — Validation Audit, Reliability, Limitations & Responsible AI Verdict

### 5. Validation Audit (Fallback + Live 30 Cases), Unit Tests & Four Channels
Using `src/evaluate_benchmark.py` (**`deterministic_python_fallback` channel — NOT a live LLM**), live browser verification (`evidence/live_browser_runs.json`), and `unittest` (`tests/` — **25/25 tests passing**), we audited `APP_001`–`APP_030` against `data/ground_truth_manifest.json`:
- **`v1.0` -> `v1.1` -> `v1.2` (`deterministic_python_fallback`):** `v1.0` scored **18/30 (60.0%, `55.49 ms`, `1 Wrong` on `APP_018`)** -> `v1.1` preserved `null` (**19/30 = 63.33%, `53.55 ms`, 0 Wrong**) -> `v1.2` achieved **30/30 Correct (100.0% fallback, `80.45 ms`)** (`APP_018` absent tenure labeled `UNVERIFIABLE_MISSING_DATA`).

**Four Strictly Separated Verification Channels:**
1. **10-Run Deterministic Python Repeatability (`APP_001`):** `10/10` consecutive fallback runs averaged `1.071 ms` with 1 unique SHA-256 (`91925483...8cd8`).
2. **10-Run Live ChatGPT Web Reliability (`APP_001`, `outputs/browser_reliability_10_runs.csv`):** `10/10` separate fresh persistent ChatGPT chats (`11.64 s` avg, `5.74–15.66 s`) produced valid JSON, `ALL_CHECKS_PASSED`, `LOW` risk, and `PENDING_OFFICER_SIGN_OFF`.
3. **30-Case Live DeepSeek-R1 Web Audit (`APP_001`–`APP_030`, `outputs/scored_30_cases_live_browser.csv`):** `30/30 (100.0%)` exact extraction, `null` preservation (`APP_018`), and verification verdict match across Run 4, Run 2, and Batches 1–5 (`25/30` risk-tier agreement).
4. **10-Run Live Python HTTP LLM API Reliability & API Comparison:** Explicitly recorded as **`NOT_EXECUTED_API_UNAVAILABLE`** (`outputs/reliability_10_runs.csv` & `outputs/model_comparison.csv`) offline without `.env` keys rather than fabricating API output.

---

### 6. Productivity Impact, Prompt Iterations & Known Limitations

| Iteration | Single-Variable Prompt Change | Failure Fixed / Measured Impact | 30-Case Score |
| :--- | :--- | :--- | :---: |
| **`v1.0` Baseline** | Flat JSON schema, no negative constraint | Coerced absent tenure (`APP_018`) to `0`; missed bank/mandate/ID pairs | `18/30 (60.0%)` |
| **`v1.0 -> v1.1`** | Added explicit negative constraint (emit `null` when absent) | Eliminated `0`-coercion hallucination (`Wrong` dropped from 1 to 0) | `19/30 (63.33%)` |
| **`v1.1 -> v1.2`** | Split `main_form` vs. `attachments` + 26-field provenance + 5 checks | Detected all turnover, loan, tenure, GSTIN & ID mismatches (fallback) | `30/30 (100% fallback)` |

- **Productivity & 5-Criterion Rubric Impact (500 Packets/Month):** Estimated manual reading takes ~12–15 min/packet (~100–125 officer hours/month; baseline rubric **`2.50 / 5.00`**). With our `v1.2` assistant automating extraction and discrepancy math (`80.45 ms` measured across 50 packets in Python fallback; `11.64 s` avg ChatGPT `APP_001`, `13.43–25.39 s`/batch DeepSeek-R1), estimated officer review drops to ~3 min/packet (~25 hours/month, **`4.80 / 5.00` weighted rubric** across Fact/Null, Mismatch Recall, PII Boundary, Standardization, and HITL Governance; `docs/02_validation_and_benchmark.md`).
- **Known Technical Limitations:**
  1. *OCR Is NOT Implemented:* Ingestion supports digital `.txt`/`.json` packets only; scanned PDFs and image attachments are unsupported without adding a Stage 0 OCR layout parser.
  2. *Regex vs. NER PII & Offline Python HTTP APIs:* `src/pii_scrubber.py` relies on structured pattern matching (requiring statistical NER for free-text names in production), and automated `.env` Python HTTP API scripts report `NOT_EXECUTED_API_UNAVAILABLE` until API credentials are configured.
  3. *LLM Risk-Rating Subjectivity:* Live LLMs diverged from fixed Python rules on `5/30` risk ratings (`APP_003` MEDIUM vs HIGH; `APP_007`/`011`/`015`/`022` HIGH vs MEDIUM)—resolved by deterministic Python Stage 4 rules.

---

### 7. Responsible AI Governance, Go/No-Go Verdict & Mandatory AI-Use Disclosure
- **Privacy & Bias Protection:** All 50 datasets contain strictly synthetic `faker` entities (`@example.invalid`, `+91-90000-*`, `29SYNTH*`) with zero real PII, PAN, Aadhaar, or committed secrets. Stage 1 strips applicant identifiers prior to cloud inference, and objective arithmetic checks (demonstrated live with interactive tolerance switching in `src/viva_demo.py`) prevent locality or demographic bias across Bengaluru hubs.
- **Human-in-the-Loop (HITL) Governance:** Under RBI Digital Lending accountability, AI is strictly prohibited from auto-approving or auto-rejecting credit. Stage 4 locks every case at `approval_status: "PENDING_OFFICER_SIGN_OFF"` so clerical mismatches (such as `APP_004`'s transposed registration digits) receive human merchant verification rather than automated rejection.
- **Deployment Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (requiring Zero-Data-Retention API or self-hosted VPC inference, Stage 0 OCR, and mandatory human officer sign-off); **NO-GO** for autonomous AI credit decisioning.
- **Mandatory AI-Use Disclosure:** This study utilized **ChatGPT (OpenAI Free Tier `Auto`)** for paired Runs 1 & 3 plus 10 fresh-chat `APP_001` reliability runs (`outputs/browser_reliability_10_runs.csv`) and **DeepSeek-R1 (`DeepThink`)** for paired Runs 2 & 4 plus full 30-case Batches 1–5 (`outputs/scored_30_cases_live_browser.csv`). All Python pipeline code, modular validation & provenance gates, synthetic `faker` data generation, `25` unit tests, `50`-case bulk evaluations, `30`-case fallback scoring (`deterministic_python_fallback`), and statistical aggregations ran locally in Python, with full-resolution browser screenshots archived in `evidence/screenshots/`.
