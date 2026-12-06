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

#### Phase B — 4-Stage Chained Pipeline (`src/pipeline.py`)
Rather than relying on one fragile monolithic prompt, we decomposed the assistant into four sequential stages joined by strict JSON interface contracts and programmatic validation gates (`validate_stage_1`–`validate_stage_4`):

```text
[Raw Packet (.txt)]
   │
   ▼  Stage 1: PII Scrubbing Boundary  ──▶ Gate 1 (Zero raw emails/phones/PANs; 4 sections present)
[Sanitized Text]
   │
   ▼  Stage 2: Fact Extraction JSON    ──▶ Gate 2 (Separated main_form vs attachments; null preserved)
[Structured Facts JSON]
   │
   ▼  Stage 3: 9-KYC & 5-Pair Audit    ──▶ Gate 3 (Exact INR, %, month variance; all 5 pairs checked)
[Discrepancy & Completeness JSON]
   │
   ▼  Stage 4: Officer Summary Brief   ──▶ Gate 4 (Hard Lock: approval_status == "PENDING_OFFICER_SIGN_OFF")
[Officer Note + Human Sign-Off]
```

- **Stage 1 (PII Scrubbing Boundary):** Deterministically masks applicant names, `.invalid` emails, phone numbers, and tax references into `[REDACTED_*]` tokens before any extraction model sees the text.
- **Stage 2 (Separated `main_form` vs. `attachments` Extraction):** Extracts form declarations separately from supporting attachments so conflicting figures never overwrite each other.
- **Stage 3 (9-Item Completeness & 5-Pair Cross-Document Variance Audit):** Verifies 9 mandatory KYC/form items and checks `annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, and `registration_id` (`MATCH` vs. `DISCREPANCY_FLAGGED` vs. `UNVERIFIABLE_MISSING_DATA`).
- **Stage 4 (Officer Brief & Hard HITL Lock):** Generates an actionable summary note and enforces `approval_status: "PENDING_OFFICER_SIGN_OFF"`, halting execution if any prohibited disposition (`AUTO_APPROVED`, `AUTO_REJECTED`) appears.

#### Phase C — Prompt Engineering Evolution (`prompts/prompt_library.md`)
We engineered reusable templates parameterized with `[placeholders]` (`[APPLICATION_ID]`, `[SANITIZED_DOCUMENT_TEXT]`) containing all **6 building blocks** (*Role, Context, Task, Constraints, Examples, Format*) and evolved them through single-variable iterations (`v1.0 → v1.1 → v1.2`) to eliminate null-to-zero hallucinations and flat-schema blindness.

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

### 3. Live Browser Evaluation: Fast Model (ChatGPT) vs. Reasoning Model (DeepSeek-R1)
To validate our `v1.2` prompt against real-world LLMs without risking PII leakage, we first passed packets through **Stage 1 PII scrubbing**, then ran **4 controlled live prompts** in persistent browser sessions (Temporary Chat OFF so chat history remains verifiable during viva, archived in `evidence/screenshots/`):
- **Batch Comparison (Runs 1 & 2):** Both **ChatGPT (`Auto`, Fast Mode, Think OFF)** and **DeepSeek-R1 (`DeepThink` ON)** received identical scrubbed payloads containing 3 tricky defective packets: `APP_002` (turnover mismatch + missing cheque), `APP_003` (loan amount + tenure mismatch), and `APP_004` (turnover mismatch + subtle `1068` vs `1086` Udyam transposition).
- **Consistency Verification (Runs 3 & 4):** Both models independently audited clean Case #01 (`APP_001`) to verify schema determinism against our local Python baseline.

| Evaluation Criterion | Fast Model: ChatGPT (`Auto`, Free Tier, Think OFF) | Reasoning Model: DeepSeek-R1 (`DeepThink` ON) |
| :--- | :--- | :--- |
| **Accuracy** | **100%** check detection (15/15 cross-checks on 3 tricky cases; 5/5 on `APP_001`). Caught `1068`/`1086` transposition and exact INR/% variances. | **100%** check detection (15/15 cross-checks on 3 tricky cases; 5/5 on `APP_001`). Explicitly verified arithmetic in its reasoning block (`-22.037% → -22.04%`). |
| **Context Window** | ~32K–128K tokens (Free web tier); cleanly handled the ~9.3 KB 3-packet batch. | ~64K–128K tokens; comfortably accommodates full packets plus extended chain-of-thought reasoning traces. |
| **Measured Speed** | **Run 1 (3 cases): `13.4 s`** (1.9x faster on multi-case batch) \| **Run 3 (`APP_001`): `5.74 s`** | **Run 2 (3 cases): `25.39 s`** (`Thought for 10s`) \| **Run 4 (`APP_001`): `4.25 s`** (`Thought for 1s`) |
| **Cost** | Lower token cost without multi-step reasoning-token overhead. | Higher output token latency/cost when `DeepThink` generates long reasoning traces. |
| **Privacy** | Cloud web/API inference; safe only when paired with Stage 1 PII scrubbing (requires ZDR enterprise API for production). | Cloud UI requires Stage 1 scrubbing; open-weights R1 allows private VPC self-hosting inside PaySphere infrastructure. |
| **Integration** | Strict JSON with zero preamble; rated `APP_003` as `HIGH` risk (2 mandate discrepancies). | Strict JSON with zero preamble; rated `APP_003` as `MEDIUM` risk (weighted complete KYC). |

**Final Architecture Choice — Hybrid Deterministic Python + Fast LLM:** On structured `v1.2` prompts, ChatGPT Fast matched DeepSeek-R1's `100%` check accuracy while running **1.9x faster** on multi-packet batches (`13.4s` vs `25.39s`). In production, **deterministic Python** enforces Stage 1 PII scrubbing, arithmetic variance math, objective `risk_rating` rules (`0 -> LOW`, `1 -> MEDIUM`, `2+ -> HIGH`), and the HITL lock, while a **Fast LLM** handles unstructured extraction/summarization—escalating only ambiguous edge cases to Reasoning R1.

---

### 4. Core Business Question & 50-Case Execution Results
Running `src/pipeline.py` (`v1.2`) across all 50 synthetic packets completed in **`21.95 ms`** (`~0.44 ms`/packet), cleanly separating **32 passed packets (64.0%)** from **18 flagged/incomplete packets (36.0%)** containing **26 individual check failures**, with **50/50** locked to `PENDING_OFFICER_SIGN_OFF`.

Directly answering PaySphere's core business question — ***"Which onboarding checks fail most often?"***:

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures | Empirical Pattern Observed |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** | Merchants overstated declared Form turnover by +22% to +40% above 12M verified bank credits. |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** | 8 missing items total: cancelled cheque (3), address proof (2), beneficial owner (1), tenure (1), turnover (1). |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate amounts drifted by INR 200,000–400,000 from the Main Application Form. |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** | Mandate loan tenures diverged by 12–18 months from the Form request (`APP_003`, `025`, `047`). |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Subtle trailing two-digit transpositions (`UDYAM-KA-BLR-2019-1068` vs `1086`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing two-character discrepancies between Main Form and GST Certificate (`APP_015`, `043`). |

**Key Operational Takeaways for PaySphere:** Over half (**57.7%**) of all onboarding failures stem from just two checks: **Annual Turnover inflation against verified bank credits** and **incomplete KYC uploads (especially missing cancelled cheques)**. Flagging these automatically at intake prevents downstream underwriting rework.

---

## Page 3 — Validation Audit, Reliability, Limitations & Responsible AI Verdict

### 5. Validation Audit (30 Cases) & 10-Run Reliability Proof
Using `src/evaluate_benchmark.py`, we audited the first **30 packets (`APP_001`–`APP_030`)** figure-by-figure against `data/ground_truth_manifest.json`, scoring each output as *Correct*, *Partly Correct*, *Wrong*, or *Unverifiable*:
- **`v1.0` Baseline:** **18/30 Correct (60.0%)**, 11 Partly Correct, and **1 Wrong** (`APP_018` coerced missing tenure to `0`, inventing a false discrepancy).
- **`v1.1` Negative-Constraint Fix:** **19/30 Correct (63.33%)**, 11 Partly Correct, and **0 Wrong** (missing tenure accurately preserved as `null`).
- **`v1.2` Production Pipeline:** **30/30 Correct (100.0%)**, 0 Partly Correct, 0 Wrong (`APP_018` absent tenure cleanly scored `null` and labeled `UNVERIFIABLE_MISSING_DATA`).

**10-Run Reliability on Case #01 (`APP_001`):** Combining **8 consecutive local `v1.2` pipeline runs** (`0.277 ms` average, 100% identical SHA-256 `b3dbb0f9...8a97`) with **Live ChatGPT Run 3 (`5.74 s`)** and **Live DeepSeek-R1 Run 4 (`4.25 s`)** produced **10/10 (100%)** schema-valid JSON outputs, 5/5 `MATCH` checks, 0 hallucinations, and 10/10 `PENDING_OFFICER_SIGN_OFF` compliance.

---

### 6. Productivity Impact, Prompt Iterations & Known Limitations

| Iteration | Single-Variable Prompt Change | Failure Fixed / Measured Impact | 30-Case Score |
| :--- | :--- | :--- | :---: |
| **`v1.0` Baseline** | Flat JSON schema, no negative constraint | Coerced absent tenure (`APP_018`) to `0`; missed bank/mandate/ID pairs | `18/30 (60.0%)` |
| **`v1.0 → v1.1`** | Added explicit negative constraint (emit `null` when absent) | Eliminated `0`-coercion hallucination (`Wrong` dropped from 1 to 0) | `19/30 (63.33%)` |
| **`v1.1 → v1.2`** | Partitioned `main_form` vs. `attachments` + added 5 variance checks | Detected all turnover, loan, tenure, GSTIN & Udyam ID mismatches | `30/30 (100%)` |

- **Productivity & Quality Gain (500 Packets/Month):** Manual packet reading takes **~12–15 min/packet** (~100–125 officer hours/month, baseline rubric quality **2.5 / 5**). With our `v1.2` assistant performing automated extraction, cross-checking, and officer note drafting (`21.95 ms` for 50 packets locally; `4.25–13.4 s` live LLM), officer verification drops to **~3 min/packet** (~25 officer hours/month, post-iteration rubric **4.8 / 5**) — an estimated **75–80% time reduction** with consistent audit trails.
- **Known Technical Limitations:**
  1. *LLM Risk-Rating Subjectivity:* On `APP_003`, ChatGPT assigned `HIGH` risk while DeepSeek-R1 assigned `MEDIUM` risk for identical discrepancies—solved by computing `risk_rating` deterministically in Python Stage 4.
  2. *OCR Prerequisite for Production PDFs:* This benchmark processed clean structured text; production rollout at PaySphere requires adding a **Stage 0 OCR layout parser** for scanned Indian bank statements and GST PDFs before Stage 1 ingestion.

---

### 7. Responsible AI Governance, Go/No-Go Verdict & Mandatory AI-Use Disclosure
- **Privacy & Bias Protection:** All 50 datasets contain strictly synthetic `faker` entities (`@example.invalid`, `+91-90000-*`, `29SYNTH*`) with zero real PII, PAN, Aadhaar, or committed secrets. Stage 1 strips applicant identifiers prior to cloud inference, and objective arithmetic checks (demonstrated live with interactive tolerance switching in `src/viva_demo.py`) prevent locality or demographic bias across Bengaluru hubs.
- **Human-in-the-Loop (HITL) Governance:** Under RBI Digital Lending accountability, AI is strictly prohibited from auto-approving or auto-rejecting credit. Stage 4 locks every case at `approval_status: "PENDING_OFFICER_SIGN_OFF"` so clerical mismatches (such as `APP_004`'s transposed registration digits) receive human merchant verification rather than automated rejection.
- **Deployment Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (requiring Zero-Data-Retention API or self-hosted VPC inference, Stage 0 OCR, and mandatory human officer sign-off); **NO-GO** for autonomous AI credit decisioning.
- **Mandatory AI-Use Disclosure:** This academic project utilized **Antigravity AI Agent (Gemini)** for Python pipeline scaffolding, `faker` dataset generation, interactive viva demo scripting, documentation structuring, and PDF compilation; **ChatGPT (OpenAI Free Tier `Auto`)** for Live Browser Runs 1 & 3; and **DeepSeek-R1 (`DeepThink`)** for Live Browser Runs 2 & 4. All 50 bulk evaluations, 30-case scores, and statistical aggregations were computed deterministically in Python, and full-resolution prompt/output screenshots are archived in `evidence/screenshots/`.
