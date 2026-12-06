# PaySphere KYC & Loan Document Summary Assistant — Case Study No. 67 (Variant B)

**Student Name:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II) | **Date:** December 6, 2026

---

## 1. Executive Summary & Design Decisions
PaySphere (Bengaluru) processes approximately **500 merchant loan onboarding packets per month**. Manual review causes inconsistent officer notes, delayed detection of missing KYC items, and undetected numeric discrepancies between the Main Application Form and supporting attachments (GST Certificate, Bank Statement Summary & NACH Mandate, and Business Registration Document).

To resolve this safely, we designed a **4-stage chained prompt pipeline** (`src/pipeline.py`) paired with deterministic validation gates after every stage:
1. **Stage 1 (Privacy Boundary & PII Scrubbing):** Deterministically scrubs personal contact names, emails, phones, and tax references (`[REDACTED_*]`) before any external LLM sees the packet.
2. **Stage 2 (Separated Fact Extraction):** Extracts `main_form` figures separately from `attachments` using a strict JSON contract (`v1.2`), enforcing `null` for missing values rather than estimating or defaulting to `0`.
3. **Stage 3 (Completeness & Cross-Document Audit):** Checks 9 mandatory KYC items and computes exact INR, percentage, and month variances across 5 cross-document pairs (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`).
4. **Stage 4 (Officer Brief & Hard HITL Lock):** Produces a structured officer summary locked at `approval_status: "PENDING_OFFICER_SIGN_OFF"` with programmatic blocking of any `AUTO_APPROVED` / `AUTO_REJECTED` output.

**Design Decision:** We adopted a **Hybrid Python + Fast LLM architecture**, where deterministic Python enforces Gates 1–4 and arithmetic variance math while LLMs handle unstructured extraction/summarisation, escalating only ambiguous edge cases to a Reasoning model.

---

## 2. Problem Canvas & 4-Stage Workflow Summary

| Canvas Dimension | PaySphere Bengaluru Specification (Variant B) |
| :--- | :--- |
| **User** | PaySphere Bengaluru KYC & Credit Onboarding Officers (500 merchant packets/month). |
| **Input** | Synthetic 4-section packets: Main Form + GST Certificate + Bank Statement & Mandate + Business Registration Doc. |
| **Output** | Validated JSON summaries (`all_50_summaries.json`), bulk failure CSV, and Human-in-the-Loop officer notes. |
| **Pain Point** | Slow manual review, inconsistent summaries, missed KYC fields, and silent Form-vs-Attachment mismatches. |
| **Success Measure** | 100% mismatch detection across 5 pairs, 100% JSON schema determinism, 0 AI auto-decisions. |
| **Key Risks** | PII exposure to cloud LLMs, `null`-to-`0` coercion hallucinations, missed 2-digit ID transpositions, automation bias. |

**Workflow Flow:** `Start ([...])` -> `Stage 1 PII Scrub [...]` -> `Gate 1 Zero PII {...}` -> `Stage 2 Form vs Attachment JSON [...]` -> `Gate 2 Schema/Null {...}` -> `Stage 3 Completeness & 5 Cross-Checks [...]` -> `Gate 3 Variance Check {...}` -> `Stage 4 Officer Note [...]` -> `Gate 4 HITL Lock {...}` -> `Officer Sign-Off [[...]]` -> `End ([...])`.

---

## 3. Measured Results: 50-Case Evaluation, 30-Case Audit & Business Question

We generated **50 strictly synthetic Bengaluru merchant packets** (`seed=42`) using Python `faker` (`32` clean = `64.0%`, `18` defective = `36.0%`). Running `src/pipeline.py` (`v1.2`) across all 50 packets completed in **`21.95 ms`** (`~0.44 ms`/packet) with **50/50** locked to `PENDING_OFFICER_SIGN_OFF`.

### Answer to Business Question: *"Which onboarding checks fail most often?"*

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures |
| :---: | :--- | :---: | :---: | :---: |
| 1 | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** |
| 2 | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** |
| 3 | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** |
| 4 | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** |
| 5 | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** |
| 6 | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** |

**Finding:** **Annual Turnover Mismatch (18.0% of packets)** is the single most frequent onboarding check failure (merchants declaring +22% to +40% above verified bank credits), followed by **Missing Mandatory KYC Fields (12.0%)**, led by unattached cancelled cheques (`3` cases) and missing address proofs (`2` cases).

### 30-Case Scored Audit & 10-Run Reliability Summary
- **30-Case Audit (`APP_001`–`APP_030`):** `v1.0` scored **18/30 Correct (60.0%)**, 11 Partly Correct, 1 Wrong (`APP_018` coerced missing tenure to `0`); `v1.1` scored **19/30 Correct (63.33%)**, 11 Partly Correct, 0 Wrong; `v1.2` achieved **30/30 Correct (100.0%)**, 0 Partly Correct, 0 Wrong (preserving `APP_018`'s absent tenure as `null` and `UNVERIFIABLE_MISSING_DATA`).
- **10-Run Reliability on Case #01 (`APP_001`):** Across 8 consecutive local `v1.2` runs (`0.277 ms` avg, identical SHA-256 `b3dbb0f9...8a97`) plus Live ChatGPT Run 3 (`5.74 s`) and Live DeepSeek-R1 Run 4 (`4.25 s`), **10/10 runs (100%)** produced valid JSON, 5/5 `MATCH` checks, 0 hallucinations, and `PENDING_OFFICER_SIGN_OFF`.

---

## 4. Live Multi-Model Comparison (Fast Model vs. Reasoning Model)

Both models were tested live in the built-in browser on identical Stage 1 PII-scrubbed packets (`APP_002`, `APP_003`, `APP_004` in Runs 1–2; `APP_001` in Runs 3–4) with persistent chat history preserved for viva demonstration:

| Criterion | Fast Model: ChatGPT (`Auto`, Think OFF) | Reasoning Model: DeepSeek-R1 (`DeepThink` ON) |
| :--- | :--- | :--- |
| **Accuracy** | **100%** (15/15 cross-checks on 3 tricky cases; 5/5 on Case #01). Caught `1068`/`1086` transposition. | **100%** (15/15 cross-checks on 3 tricky cases; 5/5 on Case #01). Verified math step-by-step. |
| **Speed (Measured)** | **Run 1 (3 cases): `13.4 s`** (1.9x faster on batch) \| **Run 3 (`APP_001`): `5.74 s`** | **Run 2 (3 cases): `25.39 s`** (`Thought for 10s`) \| **Run 4 (`APP_001`): `4.25 s`** (`Thought for 1s`) |
| **Context Window** | ~32K–128K tokens (Free web tier); fits multi-packet batches. | ~64K–128K tokens; accommodates packet + long reasoning trace. |
| **Cost & Privacy** | Low token overhead; cloud upload mitigated by Stage 1 scrubbing (needs ZDR API in prod). | Higher reasoning-token overhead; open-weights R1 supports private VPC self-hosting. |
| **Integration** | Strict JSON output; rated `APP_003` as `HIGH` risk (2 mandate discrepancies). | Strict JSON output; rated `APP_003` as `MEDIUM` risk (noted complete KYC). |

*Full-resolution screenshots of the live ChatGPT and DeepSeek-R1 prompts and JSON outputs are archived in `evidence/screenshots/`.*

**Productivity Impact (500 Packets/Month):** Manual review (`~12–15 min`/packet, ~100–125 hrs/month, rubric `2.5/5`) improves to AI triage + officer verification (`~3 min`/packet, ~25 hrs/month, rubric `4.8/5`) — a **~75–80% time reduction** with standardized audit trails.

---

## 5. Prompt Iterations, Limitations, Responsible AI & Disclosure

### Single-Variable Prompt Iterations & Limitations
- **`v1.0` → `v1.1`:** Added explicit negative constraint against guessing/defaulting missing values to `0`, eliminating `Wrong` distortions (`60.0% → 63.33%`).
- **`v1.1` → `v1.2`:** Separated `main_form` vs `attachments` namespaces and enforced all 5 cross-document checks with Gate 3/4 contracts (`63.33% → 100.0%`).
- **Key Limitations:** Subjective LLM risk-rating variance (`HIGH` vs `MEDIUM` on `APP_003`) requires deterministic Python scoring in Stage 4; real production deployments will also need a Stage 0 OCR layer for scanned Indian bank statements.

### Responsible AI Review & Go/No-Go Recommendation
- **Privacy & Bias:** Zero real PII, PAN, Aadhaar, or API keys exist anywhere; Stage 1 scrubs personal contact details before external inference, and arithmetic rules eliminate locality/category bias.
- **Human-in-the-Loop (HITL) Verdict:** **CONDITIONAL GO (Pilot Shadow Mode with Mandatory HITL Lock)**; **NO-GO for Autonomous Credit Approval/Rejection**, preserving RBI digital lending accountability.

### Mandatory AI-Use Disclosure
This project used **Antigravity AI Agent (Gemini)** for Python pipeline scaffolding, synthetic dataset automation, documentation structuring, and PDF compilation; **ChatGPT (OpenAI Free Tier)** for Live Browser Runs 1 & 3; and **DeepSeek-R1 (`DeepThink`)** for Live Browser Runs 2 & 4. All 50 bulk records and evaluation metrics were deterministically verified in local Python scripts.
