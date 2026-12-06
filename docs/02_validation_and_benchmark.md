# Validation, Benchmark & Improvement Log — PaySphere (Case Study No. 67, Variant B)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Source Artifacts:** [`outputs/scored_30_cases.csv`](../outputs/scored_30_cases.csv), [`outputs/validation_metrics.json`](../outputs/validation_metrics.json), [`evidence/live_browser_runs.json`](../evidence/live_browser_runs.json)

---

## 1. 30-Case Scored Audit Table (`APP_001` – `APP_030`)

Every extracted figure (annual turnover, requested loan amount, loan tenure, and Registration ID / GSTIN) is compared against `data/ground_truth_manifest.json`. Each case is scored as **Correct**, **Partly Correct**, **Wrong**, or **Unverifiable**.  
*(Note: On `APP_018`, the source Main Form tenure is `[NOT PROVIDED]`; `v1.2` accurately extracts `null` and labels the cross-document tenure check `UNVERIFIABLE_MISSING_DATA`—hence pipeline handling is `Correct` while the tenure check itself is explicitly marked `Unverifiable`.)*

| Case ID | Merchant Trade Name | Turnover (Form / Bank INR) | Loan (Form / Mandate INR) | Tenure (Form / Mandate mo) | ID Check (Form vs Att.) | `v1.2` Status | `v1.0` Score | `v1.1` Score | `v1.2` Score |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `APP_001` | Kaveri Foods | 10.40M / 10.40M | 700k / 700k | 12 / 12 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_002` | Nandi Distributors | 5.40M / **4.21M** | 1.10M / 1.10M | 18 / 18 | MATCH | `FLAGGED_AND_INCOMPLETE` | Partly Correct | Partly Correct | **Correct** |
| `APP_003` | Deccan Supply Co | 9.80M / 9.80M | 1.70M / **1.40M** | 12 / **24** | MATCH | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_004` | Malnad Mart | 5.20M / **3.74M** | 2.00M / 2.00M | 48 / 48 | **REG_ID MISMATCH** (`1068`/`1086`) | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_005` | Sahyadri Foods | 11.40M / 11.40M | 2.40M / 2.40M | 48 / 48 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_006` | Vijaya Distributors | 5.20M / 5.20M | 1.80M / 1.80M | 48 / 48 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_007` | Cauvery Supply Co | 12.60M / **8.19M** | 400k / 400k | 18 / 18 | MATCH | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_008` | Bengaluru Mart | 5.80M / 5.80M | 800k / 800k | 18 / 18 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_009` | GardenCity Foods | 3.60M / **2.34M** | 600k / 600k | 36 / 36 | MATCH (Missing Addr) | `FLAGGED_AND_INCOMPLETE` | Partly Correct | Partly Correct | **Correct** |
| `APP_010` | Silicon Distributors | 13.20M / 13.20M | 1.50M / 1.50M | 48 / 48 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_011` | Metro Supply Co | 12.60M / 12.60M | 500k / **200k** | 36 / 36 | MATCH | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_012` | Apex Mart | 7.20M / 7.20M | 600k / 600k | 48 / 48 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_013` | Namma Foods | 13.00M / **9.36M** | 2.40M / 2.40M | 48 / 48 | MATCH (Missing BO) | `FLAGGED_AND_INCOMPLETE` | Partly Correct | Partly Correct | **Correct** |
| `APP_014` | Horizon Distributors | 11.40M / 11.40M | 600k / 600k | 12 / 12 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_015` | Swadeshi Supply Co | 12.20M / 12.20M | 1.30M / 1.30M | 12 / 12 | **GSTIN MISMATCH** | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_016` | Bharath Mart | 13.40M / 13.40M | 700k / 700k | 36 / 36 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_017` | Lotus Foods | 8.20M / 8.20M | 2.40M / 2.40M | 24 / 24 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_018` | Crescent Distributors | 7.00M / 7.00M | 1.50M / 1.50M | **`null`** / 18 (`Unverifiable`) | MATCH | `INCOMPLETE_KYC` | **Wrong** | Correct | **Correct** |
| `APP_019` | Summit Supply Co | 11.20M / 11.20M | 2.50M / 2.50M | 12 / 12 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_020` | Prime Mart | 10.40M / 10.40M | 900k / 900k | 48 / 48 | MATCH (Missing Cheque+Addr) | `INCOMPLETE_KYC` | Correct | Correct | **Correct** |
| `APP_021` | Kaveri Foods | 4.40M / 4.40M | 1.80M / 1.80M | 36 / 36 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_022` | Nandi Distributors | 10.40M / **6.76M** | 2.60M / 2.60M | 48 / 48 | MATCH | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_023` | Deccan Supply Co | 13.00M / 13.00M | 2.80M / 2.80M | 12 / 12 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_024` | Malnad Mart | 12.80M / 12.80M | 500k / 500k | 24 / 24 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_025` | Sahyadri Foods | 5.80M / 5.80M | 600k / 600k | 18 / **36** | MATCH | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_026` | Vijaya Distributors | 5.00M / 5.00M | 2.40M / 2.40M | 36 / 36 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_027` | Cauvery Supply Co | 13.60M / 13.60M | 2.40M / 2.40M | 36 / 36 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_028` | Bengaluru Mart | 5.60M / 5.60M | 800k / **1.20M** | 18 / 18 | **REG_ID MISMATCH** (`1476`/`1467`) | `FLAGGED_DISCREPANCY` | Partly Correct | Partly Correct | **Correct** |
| `APP_029` | GardenCity Foods | 5.60M / 5.60M | 2.70M / 2.70M | 48 / 48 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |
| `APP_030` | Silicon Distributors | 13.80M / 13.80M | 2.20M / 2.20M | 36 / 36 | MATCH | `ALL_CHECKS_PASSED` | Correct | Correct | **Correct** |

**30-Case Score Summary (Evaluated via `deterministic_python_fallback`, NOT a Live LLM):**
- **`v1.0` Baseline (`55.49 ms`):** `18 Correct (60.0%)`, `11 Partly Correct`, `1 Wrong`, `0 Unverifiable`
- **`v1.1` Negative-Constraint Fix (`53.55 ms`):** `19 Correct (63.33%)`, `11 Partly Correct`, `0 Wrong`, `0 Unverifiable`
- **`v1.2` Cross-Doc + JSON + Provenance Contract (`80.45 ms`):** **`30 Correct (100.0%)` via `deterministic_python_fallback`**, `0 Partly Correct`, `0 Wrong`, `0 Unverifiable` (`APP_018` tenure pair accurately preserved `null` and labeled `UNVERIFIABLE_MISSING_DATA`).

---

## 2. Three Separated Verification Channels (`APP_001` & Browser Evidence)

To avoid conflating deterministic Python code execution with live LLM API reliability or historical browser chats, evaluation logs strictly separate all three channels:

| Verification Channel | Execution Status | Latency / Timing | JSON Valid? | `approval_status` Lock | Output Match / Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **1. 10-Run Deterministic Python Repeatability** (`APP_001`, `10` consecutive fallback runs) | **EXECUTED** | `1.071 ms` avg (`1.056–1.096 ms`) | **10/10 PASS** | `PENDING_OFFICER_SIGN_OFF` | Identical SHA-256 (`91925483...8cd8`, 1 unique hash); Python repeatability only |
| **2. 10-Run Live Python LLM API Reliability** (`gpt-4o-mini` via `src/llm_client.py`) | **`NOT_EXECUTED_API_UNAVAILABLE`** | `NOT_EXECUTED` | `NOT_EXECUTED` | `NOT_EXECUTED` | Blocked cleanly without fabricating results because `.env` has no `LLM_API_KEY` |
| **3. 4 Historical Manual Browser Experiments** (`evidence/live_browser_runs.json` — Runs 1–4) | **HISTORICAL** | ChatGPT: `13.4s` / `5.74s`<br>DeepSeek-R1: `25.39s` / `4.25s` | **4/4 PASS** | `PENDING_OFFICER_SIGN_OFF` | Manual browser sessions on `APP_002–004` (Runs 1–2) & `APP_001` (Runs 3–4); 8 screenshots archived |

**Verified Channel Summary:** `10 / 10` deterministic Python schema repeatability (`APP_001`), `4 / 4` historical manual browser confirmations with `0` hallucinations, `50 / 50` strict HITL approval lock compliance, and `0 / 10` live Python LLM API reliability runs executed (`NOT_EXECUTED_API_UNAVAILABLE` until configured in `.env`).

### Documented Hallucinations / Errors in `v1.0` & Exact Fixes Applied
1. **Error 1 — Missing Value Distortion (`APP_018` & `APP_035`):** Under `v1.0`, absent fields marked `[NOT PROVIDED]` were coerced to `0` (`requested_tenure_months: 0` on `APP_018`, producing a false-positive `+18 month` discrepancy instead of missing-data flagging).
   - **Exact Fix (`v1.1`):** Added negative constraint: *"Do not infer, estimate, or default missing figures to `0`; output `null` verbatim if absent."*
2. **Error 2 — Silent Attachment Mismatch Blindness (`APP_002`, `APP_003`, `APP_004`, etc.):** Under `v1.0`/`v1.1`, flat extraction schemas merged Main Form and Attachment figures or checked only GST turnover, missing Bank Credit turnover drops (-22% to -40%), NACH Mandate loan/tenure drift, and 2-digit Registration ID transpositions (`1068` vs `1086`).
   - **Exact Fix (`v1.2`):** Partitioned Stage 2 JSON into `main_form` vs `attachments` namespaces and added Stage 3 mandatory 5-check variance evaluation with Gate 3 validation.

---

## 3. Business Question Answer: *"Which onboarding checks fail most often?"*

Across all **50 synthetic Bengaluru merchant packets** (`32` clean = `64.0%`, `18` defective = `36.0%`), **`26` individual onboarding check failures** occurred across 6 check categories:

| Rank | Onboarding Check Category | Failed Cases | % of 50 Packets | Share of 26 Failures | Empirical Pattern Observed |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** | Most frequent failure; merchants overstate Form turnover by +22% to +40% compared to 12M verified bank credits (`APP_002`, `004`, `007`, `009`, `013`, `022`, `031`, `039`, `047`). |
| **2** | **Missing Mandatory KYC / Form Fields** | **6** | **12.0%** | **23.1%** | 8 missing fields total across 6 packets: `kyc.cancelled_cheque` (3), `kyc.address_proof` (2), `kyc.beneficial_owner_declaration` (1), `requested_tenure_months` (1), `declared_annual_turnover_inr` (1). |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** | NACH mandate differs by INR 2L–4L from Main Form (`APP_003`, `011`, `028`, `039`). |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** | Mandate tenure differs by 12–18 months from Main Form (`APP_003`, `025`, `047`). |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** | Subtle trailing digit transpositions (`1068`/`1086` in `APP_004`, `1476`/`1467` in `APP_028`). |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** | Trailing 2-character GSTIN discrepancy (`APP_015`, `APP_043`). |

**Executive Answer:** **Annual Turnover Mismatch between the Main Application Form and 12-Month Verified Bank Credits is the #1 most frequent onboarding check failure (18.0% of all applications, 34.6% of all failures)**, followed closely by **Missing Mandatory KYC / Form Fields (12.0% of applications)**, led by missing cancelled cheques.

---

## 4. Live Multi-Model Tool Comparison (Fast Model vs. Reasoning Model)

Tested live on identical Stage 1 PII-scrubbed packets (`APP_002`, `APP_003`, `APP_004` in Runs 1–2; `APP_001` in Runs 3–4) using the `v1.2` prompt:

| Criterion | Fast Model: **ChatGPT (`Auto`, Free Tier, Think OFF)** | Reasoning Model: **DeepSeek-R1 (`DeepThink` ON)** |
| :--- | :--- | :--- |
| **Accuracy (Live Runs 1 & 3)** | **100% check accuracy** (15/15 cross-checks on 3 tricky cases; 5/5 on Case #01). Caught `1068` vs `1086` transposition & all exact INR/% variances. | **100% check accuracy** (15/15 cross-checks on 3 tricky cases; 5/5 on Case #01). Explicit step-by-step verification in reasoning trace before emitting JSON. |
| **Context Window** | ~32K–128K tokens (Free web tier dynamic routing); comfortably fits multi-packet batches. | ~64K–128K tokens; handles multi-packet audit plus long chain-of-thought reasoning trace. |
| **Measured Speed (Live)** | **Run 1 (3 cases): `13.4 s`** (1.9x faster on complex multi-case batch)<br>**Run 3 (Case #01): `5.74 s`** | **Run 2 (3 cases): `25.39 s`** (`Thought for 10 seconds`)<br>**Run 4 (Case #01): `4.25 s`** (`Thought for 1 second`) |
| **Cost** | Free web tier / low API token cost (no hidden reasoning-token multiplier). | Free web tier / higher reasoning-token output overhead when batches require extended `DeepThink`. |
| **Privacy** | Requires external cloud upload; safe here **only** because Stage 1 scrubbed all PII beforehand. Enterprise requires ZDR API. | External cloud inference; requires strict Stage 1 PII scrubbing or self-hosted open-weights R1 deployment inside PaySphere VPC. |
| **Integration & Consistency** | Clean strict JSON without preamble; assigned `HIGH` risk to `APP_003` (2 mandate discrepancies). | Clean strict JSON; assigned `MEDIUM` risk to `APP_003` (noted KYC complete). Shows why Stage 3/4 deterministic rules are essential. |

**Justified Final Architecture Choice:** **Hybrid Deterministic Python + Fast Model Pipeline** (`src/pipeline.py` Gates 1–4 + Fast LLM extraction for unstructured/scanned OCR packets), escalating **only ambiguous edge-case escalations** to a Reasoning Model (`DeepSeek-R1`). Why: On structured `v1.2` prompts, ChatGPT Fast (`13.4s`) achieved identical 100% discrepancy accuracy to DeepSeek-R1 (`25.39s`) at nearly half the multi-packet latency, while Python Stage 3/4 guarantees deterministic variance math, objective `risk_rating`, and a hard `PENDING_OFFICER_SIGN_OFF` lock.

---

## 5. Productivity, Rubric Scoring & Improvement Reflection

### Before vs. After Productivity & Quality Measurement (500 Packets / Month Scale)
- **Before (Manual Officer Review Estimate):** ~12–15 minutes per packet (~100–125 officer hours/month for 500 packets); ad-hoc summaries with high risk of missing subtle digit transpositions (`1068`/`1086`) or inconsistent note formatting (**Baseline Rubric Quality: 2.5 / 5**).
- **After (`v1.2` AI-Assisted + Human Sign-Off):** `80.45 ms` measured automated triage across all 50 packets in Python fallback mode (`~1.61 ms`/packet; or `4.25–13.4s` observed in historical live browser runs) + ~3 minutes estimated human verification & sign-off per packet (~25 officer hours/month), with **100% structured audit notes & zero missed discrepancies** (**Post-Iteration Rubric Quality: 4.8 / 5**).

### Single-Variable Iteration Log & Reflection
- **Iteration 1 (`v1.0` -> `v1.1`):** Changed only negative constraints. Fixed `0`-coercion (`APP_018` `Wrong` -> `Correct`), moving 30-case fallback accuracy `60.0% -> 63.33%`.
- **Iteration 2 (`v1.1` -> `v1.2`):** Changed only JSON schema & cross-document check pairing (`main_form` vs `attachments`). Eliminated all 11 `Partly Correct` gaps, moving 30-case fallback accuracy `63.33% -> 100.0%`.
- **What Worked:** Separating `main_form` vs `attachments` before comparing figures; pairing LLM semantic extraction with deterministic Python arithmetic/HITL validation gates.
- **What Failed / Current Limitations:** Relying on an LLM for subjective `risk_rating` caused divergence (`HIGH` vs `MEDIUM` on `APP_003`) until fixed via deterministic rules; **OCR is NOT implemented** (scanned PDFs and image attachments are unsupported); regex PII scrubbing does not replace statistical NER for unstructured free text; and live cloud Python API benchmarks require `.env` credentials (`NOT_EXECUTED_API_UNAVAILABLE` offline).
- **Future Improvement:** Add a validated Stage 0 OCR layout parser + statistical NER PII scrubber and deploy open-weights DeepSeek-R1 / Llama inside PaySphere's Bengaluru VPC so zero packet data leaves organizational infrastructure.
