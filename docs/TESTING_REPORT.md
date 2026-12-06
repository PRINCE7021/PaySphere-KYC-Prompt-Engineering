# Testing & Verification Report — PaySphere KYC Assistant

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Verification Date:** `2026-12-06`  
**Primary Artifacts:** [`outputs/validation_metrics.json`](../outputs/validation_metrics.json), [`outputs/scored_30_cases.csv`](../outputs/scored_30_cases.csv), [`outputs/reliability_10_runs.csv`](../outputs/reliability_10_runs.csv), [`outputs/model_comparison.csv`](../outputs/model_comparison.csv)

---

## 1. Automated Unit & Integration Test Suite (`tests/`)

Executed via `python3 -m unittest discover -s tests -v`:

| Test Module | Scope Verified | Tests Run | Result |
| :--- | :--- | :---: | :---: |
| [`tests/test_pii.py`](../tests/test_pii.py) | All 50 synthetic packets pass Gate 1; missing section blocking; leaked email/phone/PAN/Aadhaar/UPI blocking; multi-format masking (`Director Name`, raw account, IFSC, UPI) while retaining merchant GSTIN/Reg ID | 4 | **PASS** |
| [`tests/test_extraction.py`](../tests/test_extraction.py) | Dynamic loading & rendering of `prompts/prompt_library.md` across `v1.0`/`v1.1`/`v1.2`; markdown JSON fence stripping; unconfigured API reporting `API_UNAVAILABLE`; mocked HTTP LLM extraction (`extraction_method="llm_api"`); strict `--mode llm` failure vs `--mode auto` fallback; `v1.0` `0`-coercion vs `v1.1`/`v1.2` `null` preservation | 6 | **PASS** |
| [`tests/test_validation.py`](../tests/test_validation.py) | Numeric missing/unverifiable states & tolerance checks; strict case/space identifier normalization catching `1068`/`1086` transposition; rejection of string placeholders in numeric fields; Gate 4 blocking autonomous approval/rejection strings | 5 | **PASS** |
| [`tests/test_pipeline.py`](../tests/test_pipeline.py) | End-to-end clean (`APP_001`) & defective (`APP_002`, `APP_003`, `APP_004`) execution; 50-packet batch invariant (`32` clean, `18` defective, `50/50` `PENDING_OFFICER_SIGN_OFF`); `viva_demo.py` tolerance isolation on `APP_002`/`APP_003` | 3 | **PASS** |
| [`tests/test_evaluation.py`](../tests/test_evaluation.py) | Full execution of `evaluate_all()` generating `scored_30_cases.csv`, `validation_metrics.json`, `reliability_10_runs.csv`, and honest `NOT_EXECUTED_API_UNAVAILABLE` status separation | 1 | **PASS** |
| **TOTAL** | **All 5 Test Files** | **19** | **19 PASSED (`0.387 s`)** |

---

## 2. Full 50-Packet Pipeline Run (`src/pipeline.py --mode auto --prompt-version v1.2`)

Because `.env` holds no live cloud API credentials in this workspace, `--mode auto` logged:
`[WARNING] paysphere.pipeline: LLM API credentials not configured in environment; running explicit deterministic_python_fallback.`

| Metric | Observed Output (`outputs/validation_metrics.json`) |
| :--- | :--- |
| **Total Packets Processed** | `50` (`APP_001` – `APP_050`) |
| **Execution Method** | `deterministic_python_fallback` |
| **Clean Cases (`ALL_CHECKS_PASSED`, `LOW` risk)** | `32` (`64.0%`) |
| **Defective / Incomplete Cases** | `18` (`36.0%`): `12` `FLAGGED_DISCREPANCY`, `3` `FLAGGED_AND_INCOMPLETE`, `3` `INCOMPLETE_KYC` |
| **Risk Rating Breakdown** | `32` `LOW`, `10` `HIGH`, `8` `MEDIUM` |
| **HITL Guardrail Compliance** | `50 / 50 (100.0%)` locked at `PENDING_OFFICER_SIGN_OFF` |

### Onboarding Check Failure Ranking Across All 50 Packets
1. **Annual Turnover Mismatch (Form vs. Bank Credits):** `9` cases (`18.0%`)
2. **Missing Mandatory KYC / Form Field(s):** `6` cases (`12.0%` — `kyc.cancelled_cheque`: 3, `kyc.address_proof`: 2, `kyc.beneficial_owner_declaration`: 1, `main_form.requested_tenure_months`: 1, `main_form.declared_annual_turnover_inr`: 1)
3. **Loan Amount Mismatch (Form vs. NACH Mandate):** `4` cases (`8.0%`)
4. **Loan Tenure Mismatch (Form vs. NACH Mandate):** `3` cases (`6.0%`)
5. **Business Registration ID Mismatch (Form vs. Reg Doc):** `2` cases (`4.0%`)
6. **GSTIN Mismatch (Form vs. GST Certificate):** `2` cases (`4.0%`)

---

## 3. Prompt Version Benchmark (`APP_001` – `APP_030` Ground-Truth Audit)

Executed by `src/evaluate_benchmark.py` across `v1.0`, `v1.1`, and `v1.2` (`evaluation_channel: deterministic_python_fallback`):

| Version | Key Design Change | 50-Packet Runtime (ms) | Correct (/30) | Partly Correct (/30) | Wrong (/30) | Accuracy (/30) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| `v1.0` | Flat schema + no missing-data constraint | `51.36 ms` | `18` | `11` | `1` (`APP_018`) | `60.0%` |
| `v1.1` | Preserves `null` instead of coercing `[NOT PROVIDED]` to `0` | `49.66 ms` | `19` | `11` | `0` | `63.33%` |
| `v1.2` | `main_form` vs `attachments` schema + Stage 3 5-check audit | `71.24 ms` | `30` | `0` | `0` | **`100.0%`** |

---

## 4. Methodological Separation: Repeatability vs. Live LLM API vs. Historical Browser Tests

To prevent conflating deterministic Python code execution with stochastic LLM inference, the evaluation harness strictly separates all three channels:

| Evaluation Channel | Status | Result Summary | Source Artifact |
| :--- | :---: | :--- | :--- |
| **1. Deterministic Python Repeatability (`APP_001`, 10 runs)** | **EXECUTED** | `10/10` valid schemas; `1` unique SHA-256 (`64d4d2b120373c1236f6438fef99888355b8f86339116be64593db169af58cbe`); `0.984 ms` avg (`0.910–1.074 ms`) | `outputs/validation_metrics.json` |
| **2. Python Live LLM API 10-Run Reliability (`gpt-4o-mini`)** | **`NOT_EXECUTED_API_UNAVAILABLE`** | `0 / 10` runs executed because no `LLM_API_KEY` is configured in `.env`. Re-runs cleanly once API key is provided. | `outputs/reliability_10_runs.csv` |
| **3. Python Automated API Model Comparison (`fast` vs `reasoning`)** | **`NOT_EXECUTED_API_UNAVAILABLE`** | `python_api_fast` (`gpt-4o-mini`) and `python_api_reasoning` (`deepseek-reasoner`) logged as `NOT_EXECUTED_API_UNAVAILABLE`. | `outputs/model_comparison.csv` |
| **4. Historical Manual Browser Sessions (Prior Baseline)** | **HISTORICAL** | 4 browser UI runs on ChatGPT Auto (`13.4s` on `APP_002–004`; `5.74s` on `APP_001`) and DeepSeek-R1 DeepThink (`25.39s` on `APP_002–004`; `4.25s` on `APP_001`) preserved with 8 screenshots. | `evidence/live_browser_runs.json` |

---

## 5. Productivity Comparison & Honesty Statement

- **Baseline Manual Underwriting Time (Domain Assumption / Estimate):** In PaySphere's manual triage workflow (~500 applications/month), human officers spend ~12–15 minutes per packet cross-reading the 4 documents and checking subtle digit transpositions.
- **Measured System Speed:** Local Python triage across all 50 packets completes in `71.24 ms` (`~1.42 ms`/packet) in deterministic fallback mode; historical single/multi-packet cloud browser sessions completed in `4.25–25.39 s`, after which an officer reviews the pre-flagged packet in ~3 minutes.
- **Unverified / Excluded Live API Metrics:** Exact live cloud API latency distributions (`p50`/`p95`), per-token API dollar costs, and stochastic JSON variance across 10 Python HTTP API runs were **not executed in this environment** because no API keys exist in `.env`. Mocked HTTP extraction behavior is verified in `tests/test_extraction.py`.
