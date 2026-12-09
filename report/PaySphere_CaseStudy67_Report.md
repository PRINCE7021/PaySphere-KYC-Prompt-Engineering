# PaySphere (Bengaluru) — KYC & Loan Document Summary Assistant

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II) | **Case Study:** No. 67 (Variant B)  
**Repository:** https://github.com/PRINCE7021/PaySphere-KYC-Prompt-Engineering | **Submission Date:** December 6, 2026

---

## Page 1 — Case Study Scope, Problem Canvas & Start-to-End Methodology

### 1. Understanding Case Study No. 67 (Variant B) & Problem Canvas
PaySphere is a Bengaluru-based digital lending and merchant payments platform onboarding roughly **500 merchant loan packets per month**. Every application packet contains four distinct documents:
1. **Main Application Form** (declared annual turnover, requested loan amount, loan tenure, GSTIN, Udyam/business registration ID, mandatory KYC checkboxes)
2. **GST Certificate** (registered GSTIN, legal trade name, GST-reported turnover, registration status)
3. **Bank Statement Summary & NACH Mandate** (12-month verified bank credit inflows, mandate loan amount, mandate loan tenure, cancelled cheque verification)
4. **Business Registration Document** (Udyam / Karnataka Shops & Establishment registration ID, entity type, locality, address & beneficial owner verification)

Manual review causes three operational bottlenecks: **(1)** slow **12–15 min/packet** inspection with inconsistent handwritten summaries; **(2)** silent Main Form vs. Attachment discrepancies (inflated turnover vs. verified bank credits, NACH mandate amount/tenure drift, or subtle 2-digit ID transpositions); and **(3)** privacy and auditability hazards when raw PII packets are pasted into cloud AI tools without verification gates. Management's core question is: ***"Which onboarding checks fail most often?"***

| Canvas Dimension | PaySphere Bengaluru Specification (Case Study No. 67, Variant B) |
| :--- | :--- |
| **User & Monthly Scale** | Bengaluru KYC & Credit Onboarding Officers reviewing ~500 merchant onboarding packets/month. |
| **Input Documents (4/pkt)** | 50 synthetic `faker` packets: Main Application Form, GST Certificate, Bank Statement & NACH Mandate, Business Registration Doc. |
| **Automated Outputs** | Stage-gated JSON (`outputs/all_50_summaries.json`), completeness & failure CSVs (`outputs/completeness_and_failure_report.csv`), and 50 HITL-locked officer briefs (`outputs/officer_notes/`). |
| **Success Criteria** | 100% 5-pair discrepancy & missing-KYC flagging, `null`-safe JSON extraction, and 0 AI auto-approvals or auto-rejections. |
| **Primary Operational Risks** | Cloud PII leakage, null-to-zero coercion (`v1.0` failure), missed 2-digit ID swaps (`1068`/`1086`), and officer automation bias. |

---

### 2. How We Worked Start-to-End (Chronological Phases 1 to 4)

- **Step 1 — Privacy-Safe Synthetic Corpus (`src/generate_synthetic_data.py`):** Using Python `faker` (`en_IN`, `seed=42`), we generated **50 fictional Bengaluru merchant packets** (`.json` and `.txt`) plus `data/ground_truth_manifest.json` with zero real PII (`@example.invalid`, `+91-90000-*`, `29SYNTH*`): **32 clean packets (64.0%)** and **18 defective packets (36.0%)** holding **26 seeded check failures** (turnover inflation, mandate drift, GSTIN mismatches, Udyam `1068`/`1086` swaps, missing KYC, and `[NOT PROVIDED]` fields).
- **Step 2 — Modular 4-Stage Chained Pipeline & Validation Gates (`src/pipeline.py` & Modules):** Rather than trusting one mega-prompt that leaks PII or miscalculates percentages, we decomposed verification into four chained stages guarded by strict Python validation gates:

```text
[Raw Packet] --> Stage 1: PII Scrubbing    --> Gate 1 (Verify zero raw email/phone/PAN/Aadhaar/UPI & 4 sections)
             --> Stage 2: Fact Extraction  --> Gate 2 (Separated main_form/attachments JSON + 26-field provenance)
             --> Stage 3: KYC & 5-Pair Audit --> Gate 3 (Completeness check + exact INR, %, month, ID comparisons)
             --> Stage 4: Officer Brief    --> Gate 4 (Hard Lock: PENDING_OFFICER_SIGN_OFF) --> [Human Officer]
```

- **Step 3 — 6-Block Prompt Library & Iterative Refinement (`prompts/prompt_library.md`):** Built tagged templates parsed at runtime by `PromptLibraryLoader` containing all **six building blocks** (*Role, Context, Task, Constraints, Examples, Format*), `[placeholders]`, 9 modular sub-components, and paired sample inputs/outputs (`APP_001`, `APP_002`, `APP_004`, `APP_018`). Evolved prompts one variable at a time (`v1.0 -> v1.1 -> v1.2`) to prevent `0`-coercion and split form/attachment namespaces.
- **Step 4 — Live Testing (ChatGPT & DeepSeek-R1) + Transparent Execution Modes:** After Stage 1 scrubbing, we ran controlled live browser evaluations in **ChatGPT** and **DeepSeek-R1** (`10` fresh ChatGPT reliability runs on `APP_001`; all `30` cases `APP_001–APP_030` audited live on DeepSeek-R1). Locally, `auto | llm | deterministic` execution enforces 26-field provenance checks against sanitized text and logs `deterministic_python_fallback` (while Python `.env` HTTP API scripts log `NOT_EXECUTED_API_UNAVAILABLE` offline without paid keys).

#### Concrete End-to-End Packet Trace (Stage 1 Scrubbed Input -> Stage 4 Audited Output)
| Packet | Stage 1 & Stage 2 Extraction (Separated Namespaces) | Stage 3 Checksum & Stage 4 HITL Officer Decision |
| :--- | :--- | :--- |
| **`APP_004` (Malnad Mart)** | Owner PII masked to `[REDACTED_*]`; `main_form` (`5.20M` turnover, ID `1068`) isolated from bank/reg attachments (`3.74M` credits, ID `1086`). | Flags **`-28.08%`** turnover drop + **`1068`/`1086`** digit swap -> `FLAGGED_DISCREPANCY / HIGH / PENDING_OFFICER_SIGN_OFF`. |
| **`APP_018` (Crescent Dist.)** | Main Form `requested_tenure_months = [NOT PROVIDED]` while bank mandate states `18` mo; 26-field source provenance checked against packet text. | Preserves **`null`** (never coerces `0`) -> tenure `UNVERIFIABLE_MISSING_DATA / INCOMPLETE_KYC / PENDING_OFFICER_SIGN_OFF`. |

---

## Page 2 — Tool Comparison (ChatGPT vs. DeepSeek-R1) & Core Business Findings

### 3. Live Fast vs. Reasoning Model Comparison (`evidence/live_browser_runs.json`)
Using identical Stage 1 PII-scrubbed `v1.2` prompts (Temporary Chat OFF, persistent chat history archived), we tested **ChatGPT (`Auto`, Fast Model, Think OFF)** head-to-head against **DeepSeek-R1 (`DeepThink ON`)** on tricky packets (`APP_002–004`) and `APP_001` (`Runs 1–4`), executed **10 fresh persistent ChatGPT sessions** on `APP_001`, and audited **all 30 cases (`APP_001–APP_030`) live on DeepSeek-R1**:

| Evaluation Criterion | Fast Model: ChatGPT (`Auto`, Free Tier, Think OFF) | Reasoning Model: DeepSeek-R1 (`DeepThink ON`) |
| :--- | :--- | :--- |
| **Accuracy & Coverage** | **100%** paired check accuracy (`15/15` on `APP_002–004`; `5/5` on `APP_001`) + **`10/10` consistent `APP_001` reliability runs**. | **100% extraction, `null` & status accuracy across all `30/30` live cases** (`APP_001–030`), catching `1068`/`1086`, `1476`/`1467`, GSTIN & `APP_018` `null`. |
| **Context Window** | ~32K–128K tokens (Free web tier); fits multi-packet audit prompts cleanly without truncation. | ~64K–128K tokens; comfortably handles 5–6 packet batches (`Batches 1–5`) plus chain-of-thought reasoning traces. |
| **Measured Speed** | **Batch (3 cases): `13.4 s`** (`1.9x` faster)<br>**10-Run `APP_001` Avg: `11.64 s`** (`5.74–15.66 s`) | **Batch (3 cases): `25.39 s`** (`10s` think) \| **`APP_001`: `4.25 s`**<br>**Batches 1–5 (5–6 cases): `13.43–23.0 s`** (`7–13s` think) |
| **Cost** | Free web tier / lower API token footprint without multi-step reasoning-token output multiplier. | Free web tier / higher output token latency & cost overhead when `DeepThink` emits extended traces. |
| **Privacy** | Cloud inference; safe here solely via Stage 1 scrubbing (production requires Zero-Data-Retention API). | Cloud UI needs Stage 1 scrubbing; open-weights R1 supports private VPC self-hosting inside PaySphere infrastructure. |
| **Integration & Risk Rules** | Strict JSON without prose; `10/10` identical `APP_001` verdicts; assigned `APP_003` `HIGH` risk. | Strict JSON across `30/30` cases; matched Python risk on `25/30` cases with **5 subjective risk divergences** (`APP_003`/`007`/`011`/`015`/`022`). |

**Justified Final Model & Architecture Choice:** We selected a **Hybrid Deterministic Python + Fast LLM Architecture**, escalating only ambiguous multi-document anomalies to DeepSeek-R1. ChatGPT Fast matched DeepSeek-R1 accuracy at **`1.9x` faster batch speed** (`13.4 s` vs. `25.39 s`) and scored `10/10` fresh-chat consistency, while DeepSeek-R1's 30-case run exposed **5/30 subjective risk-tier differences** (`APP_003` rated `MEDIUM` vs. `HIGH`; single severe mismatches rated `HIGH` vs. `MEDIUM`) — proving Python must own Stage 3 math, Stage 4 risk rules, and Gate 4 lock.

---

### 4. Core Business Findings Across All 50 Packets (*"Which onboarding checks fail most often?"*)
Executing the full 50-packet workflow in `deterministic_python_fallback` finished in **`80.45 ms`** (`~1.61 ms`/packet), cleanly classifying **32 clean packets (64.0%)** and isolating **18 defective packets (36.0%)** containing **26 individual check failures** (`3` flagged-&-incomplete, `12` discrepant, `3` incomplete KYC):

| Rank | Onboarding Check Category | Failed | % of 50 | % of 26 | Observed Evidence & Root Cause in Dataset |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank)** | **9** | **18.0%** | **34.6%** | Merchants overstated declared turnover `+22%` to `+40%` above verified bank credits. |
| **2** | **Missing Mandatory KYC / Form Fields** | **6** | **12.0%** | **23.1%** | 8 gaps: cancelled cheque (3), address proof (2), BO (1), tenure/turnover `[NOT PROVIDED]` (2). |
| **3** | **Loan Amount Mismatch (Form vs. Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate amount drifted by `INR 200,000–400,000` from Main Application Form. |
| **4** | **Loan Tenure Mismatch (Form vs. Mandate)** | **3** | **6.0%** | **11.5%** | Mandate repayment duration differed by `12–18 months` from Main Form request. |
| **5** | **Business Reg ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Trailing 2-digit transpositions (`1068` vs `1086` in `APP_004`; `1476` vs `1467` in `APP_028`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing 2-character mismatch between Form GSTIN and GST Certificate (`APP_015`, `043`). |

**Executive Answer:** Over half (**57.7%**) of all PaySphere onboarding failures stem from just two checks: **Annual Turnover inflation against 12-month bank inflows (#1)** and **Missing Mandatory KYC items, led by cancelled cheques (#2)**.

---

## Page 3 — Validation Audit, Rubric Scoring, Limitations & Responsible AI

### 5. Prompt Evolution, Hallucination Fixes & Four Verification Channels

| Version Progression | Single Variable Changed | Hallucination / Failure Fixed | 30-Case Audit Score |
| :--- | :--- | :--- | :---: |
| **`v1.0` Baseline** | Flat JSON schema, no negative constraint | Coerced absent `APP_018` tenure to `0` (invented +18m mismatch); missed attachment pairs | `18/30 (60.0%)` (1 Wrong, 11 Partly) |
| **`v1.0 -> v1.1`** | Added strict `null` negative constraint | Eliminated `0`-coercion hallucination (`Wrong=0`; `APP_018` extracted `null` properly) | `19/30 (63.33%)` (0 Wrong, 11 Partly) |
| **`v1.1 -> v1.2`** | Split `main_form`/`attachments` + provenance | Caught all bank/mandate/ID mismatches + 26-field grounding; verified 30/30 live DeepSeek-R1 | **`30/30 (100%)`** (Fallback & Live Status) |

- **Four Strictly Separated Verification Channels & `26/26` Unit Tests (`tests/`):**
  1. **10-Run Deterministic Python Repeatability (`APP_001`):** `10/10` runs averaged `1.071 ms` with `1` unique SHA-256 (`91925483...8cd8`).
  2. **10-Run Live ChatGPT Reliability (`APP_001`, `outputs/browser_reliability_10_runs.csv`):** `10/10` fresh chats (`11.64 s` avg) returned valid JSON, `ALL_CHECKS_PASSED`, `LOW` risk & `PENDING_OFFICER_SIGN_OFF`.
  3. **30-Case Live DeepSeek-R1 Audit (`outputs/scored_30_cases_live_browser.csv`):** `30/30` exact extraction & verdict match (`25/30` risk-tier match).
  4. **Python `.env` HTTP API Scripts:** Honestly logged **`NOT_EXECUTED_API_UNAVAILABLE`** offline (`outputs/reliability_10_runs.csv`, `outputs/model_comparison.csv`).

---

### 6. Weighted Solution Evaluation Rubric (`2.50 -> 4.80 / 5.00`), Impact & Limitations

| Rubric Criterion (Weight) | Manual | `v1.2` | Observed Evidence & Scoring Rationale |
| :--- | :---: | :---: | :--- |
| **C1. Fact & Null Handling (`20%`)** | `2.0` | **`5.0`** | Preserves `null` (`APP_018`) without `0`-coercion; 26-field provenance grounded against sanitized input. |
| **C2. Mismatch & ID Recall (`25%`)** | `2.0` | **`5.0`** | Detects `26/26` failures incl. `1068`/`1086`, `1476`/`1467` & GSTIN swaps (`30/30` Python & DeepSeek-R1). |
| **C3. Privacy & PII Boundary (`20%`)** | `2.5` | **`4.6`** | Gate 1 fails closed via `PIIGateError` (`-0.4`: structured regex requires statistical NER for free text). |
| **C4. Standardization & Sample I/O (`20%`)** | `2.5` | **`5.0`** | Validated JSON, CSV logs, paired prompt sample I/O (Section 6), and `50` uniform officer notes. |
| **C5. HITL & Prod Readiness (`15%`)** | `4.0` | **`4.2`** | `50/50` `PENDING` lock + `10/10` live ChatGPT (`-0.8`: no Stage 0 OCR and unexecuted offline `.env` API). |
| **Weighted Total Score (`100%`)** | **`2.50`** | **`4.80`** | **`+2.30`-point (`+92%`) quality improvement** across `26/26` passing tests & interactive localhost web UI. |

- **Productivity Impact (`500/mo`):** Estimated manual reading drops from **~12–15 min/packet** (~100–125 hrs/mo) to **~3 min/packet** (~25 hrs/mo, **~75–80% estimated savings**) alongside measured triage times of **`80.45 ms`** (Python fallback) and **`11.64–25.39 s`** (live browser).
- **Known Technical Limitations:** (1) *OCR Is NOT Implemented:* Pipeline ingests digital `.txt`/`.json` packets only; scanned PDFs/images require Stage 0 OCR. (2) *Regex vs. NER PII & Offline Python APIs:* Free-text paragraphs need statistical NER in production, and automated `.env` Python HTTP API benchmarks stay unexecuted (`NOT_EXECUTED_API_UNAVAILABLE`) offline. (3) *LLM Risk Subjectivity:* Resolved cleanly by deterministic Python Stage 4 risk rules.

---

### 7. Responsible AI Governance, Conditional Go Verdict & AI-Use Disclosure
- **Privacy, Bias & Secrets Hygiene:** All 50 packets use strictly synthetic `faker` identities (`@example.invalid`, `+91-90000-*`, `29SYNTH*`) with zero committed secrets or `.env` files. Gate 1 scrubs applicant PII prior to cloud inference, while objective numeric checks eliminate locality bias.
- **Human-in-the-Loop (HITL) & Interactive Localhost Demo (`web/`):** Under RBI Digital Lending compliance, AI never auto-approves or auto-rejects loans (`approval_status: "PENDING_OFFICER_SIGN_OFF"`, `50/50` locked). Our pure-frontend **localhost workbench** (`web/index.html` on `http://localhost:8080`) lets examiners inspect all 50 packets, vary INR tolerance dynamically, compare `v1.0` null-bug vs. `v1.2`, trigger Gate 4 HITL blocks, and test custom packets live in the browser.
- **Deployment Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (requiring Zero-Data-Retention API or self-hosted VPC inference, Stage 0 OCR, and mandatory officer sign-off); **NO-GO** for autonomous AI credit decisioning.
- **Mandatory AI-Use Disclosure:** Live LLM evaluations were conducted solely using free-tier **ChatGPT (OpenAI Auto, Think OFF)** and **DeepSeek-R1 (DeepThink ON)** on Stage 1 PII-scrubbed packets, with all Python pipeline scripts, `faker` synthetic data generation, `26` automated unit tests, frontend workbench bundle generation, and PDF compilation executed locally in Python (screenshots archived in `evidence/screenshots/`).
