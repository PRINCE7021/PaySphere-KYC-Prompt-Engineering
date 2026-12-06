# Testing & Verification Report — PaySphere KYC Assistant

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Verification Date:** `2026-12-06`  
**Primary Artifacts:** [`outputs/validation_metrics.json`](../outputs/validation_metrics.json), [`outputs/scored_30_cases.csv`](../outputs/scored_30_cases.csv), [`outputs/scored_30_cases_live_browser.csv`](../outputs/scored_30_cases_live_browser.csv), [`outputs/browser_reliability_10_runs.csv`](../outputs/browser_reliability_10_runs.csv), [`outputs/reliability_10_runs.csv`](../outputs/reliability_10_runs.csv), [`outputs/model_comparison.csv`](../outputs/model_comparison.csv)

---

## 1. Automated Unit & Integration Test Suite (`tests/`)

Executed via `python3 -m unittest discover -s tests -v`:

| Test Module | Scope Verified | Tests Run | Result |
| :--- | :--- | :---: | :---: |
| [`tests/test_pii.py`](../tests/test_pii.py) | All 50 synthetic packets pass Gate 1; missing section blocking; leaked email/phone/PAN/Aadhaar/UPI blocking; multi-format masking (`Director Name`, raw account, IFSC, UPI) while retaining merchant GSTIN/Reg ID | 4 | **PASS** |
| [`tests/test_extraction.py`](../tests/test_extraction.py) | Dynamic loading & rendering of `prompts/prompt_library.md`; markdown JSON fence stripping; unconfigured API reporting `API_UNAVAILABLE`; grounded mocked HTTP LLM extraction (`extraction_method="llm_api"`); missing provenance & incomplete-schema rejection; field-specific & cross-field unsupported-evidence downgrade to `UNVERIFIABLE`/`None`; malformed API JSON envelope handling; strict `--mode llm` failure vs `--mode auto` fallback; `v1.0` `0`-coercion vs `v1.1`/`v1.2` `null` | 10 | **PASS** |
| [`tests/test_validation.py`](../tests/test_validation.py) | Numeric missing/unverifiable states & tolerance checks; strict case/space identifier normalization catching `1068`/`1086` transposition; rejection of string placeholders in numeric fields; rejection of empty provenance, duplicate provenance, missing `confidence`, or missing `nach_mandate`; Gate 4 blocking autonomous approval/rejection | 6 | **PASS** |
| [`tests/test_pipeline.py`](../tests/test_pipeline.py) | End-to-end clean (`APP_001`) & defective (`APP_002`, `APP_003`, `APP_004`) execution; 50-packet batch invariant (`32` clean, `18` defective, `50/50` `PENDING_OFFICER_SIGN_OFF`); `viva_demo.py` tolerance isolation on `APP_002`/`APP_003` | 3 | **PASS** |
| [`tests/test_evaluation.py`](../tests/test_evaluation.py) | Isolated execution of `evaluate_all()` (`scored_30_cases.csv`, `validation_metrics.json`, `reliability_10_runs.csv`) + verification of `scored_30_cases_live_browser.csv` (`30/30`), `browser_reliability_10_runs.csv` (`10/10`), and `evidence/live_browser_runs.json` | 2 | **PASS** |
| **TOTAL** | **All 5 Test Files** | **25** | **25 PASSED** |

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

## 3. Prompt Version Benchmark (`APP_001` – `APP_030`, `deterministic_python_fallback`, NOT Live LLM)

Executed by `src/evaluate_benchmark.py` across `v1.0`, `v1.1`, and `v1.2` (**strictly `evaluation_channel: deterministic_python_fallback` — NOT evaluated against a live LLM**):

| Version | Key Design Change | 50-Packet Runtime (ms) | Correct (/30) | Partly Correct (/30) | Wrong (/30) | Accuracy (/30) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| `v1.0` | Flat schema + no missing-data constraint | `55.49 ms` | `18` | `11` | `1` (`APP_018`) | `60.0%` |
| `v1.1` | Preserves `null` instead of coercing `[NOT PROVIDED]` to `0` | `53.55 ms` | `19` | `11` | `0` | `63.33%` |
| `v1.2` | `main_form` vs `attachments` schema + 26-field provenance + Stage 3 audit | `80.45 ms` | `30` | `0` | `0` | **`100.0%`** *(fallback)* |

---

## 4. Separated Evaluation Channels (`APP_001` & Full 30-Case Live Browser Evidence)

To prevent conflating deterministic Python code execution with stochastic live web LLMs or unexecuted Python HTTP API runs, the evaluation harness strictly separates all channels:

| Evaluation Channel | Status | Result Summary | Source Artifact |
| :--- | :---: | :--- | :--- |
| **1. 10-Run Deterministic Python Repeatability (`APP_001`)** | **EXECUTED** | `10/10` valid schemas; `1` unique SHA-256 (`91925483212602450f742a2d25b8384a65a06688feee7c2cf6212edd60518cd8`); `1.071 ms` avg (`1.056–1.096 ms`) | `outputs/validation_metrics.json` |
| **2. 10-Run Live Python HTTP API Reliability (`gpt-4o-mini`)** | **`NOT_EXECUTED_API_UNAVAILABLE`** | `0 / 10` runs executed because no `LLM_API_KEY` is configured in `.env`. Re-runs cleanly once API key is provided. | `outputs/reliability_10_runs.csv` |
| **3. Python Automated HTTP API Model Comparison (`fast` vs `reasoning`)** | **`NOT_EXECUTED_API_UNAVAILABLE`** | `python_api_fast` (`gpt-4o-mini`) and `python_api_reasoning` (`deepseek-reasoner`) logged as `NOT_EXECUTED_API_UNAVAILABLE`. | `outputs/model_comparison.csv` |
| **4. 10-Run Live Browser Reliability — ChatGPT (`APP_001`)** | **EXECUTED (Live Web UI)** | `10/10` separate fresh persistent ChatGPT sessions (`Auto`, Think OFF): `10/10` valid JSON & identical `ALL_CHECKS_PASSED` / `LOW` / `PENDING_OFFICER_SIGN_OFF` (`11.64 s` avg, `5.74–15.66 s`). | `outputs/browser_reliability_10_runs.csv` |
| **5. 30-Case Live Browser Audit — DeepSeek-R1 (`APP_001`–`APP_030`)** | **EXECUTED (Live Web UI)** | `30/30` live cases across `DeepThink ON` (Run 4, Run 2, Batches 1–5; `4.25 s` single, `13.43–25.39 s` batch): `30/30` exact extraction, `null` handling (`APP_018`) & verification status; `25/30` risk-tier match (`5` subjective divergences vs Python rule). | `outputs/scored_30_cases_live_browser.csv` |
| **6. 4 Initial Side-by-Side Browser Runs (`Runs 1–4`)** | **ARCHIVED** | Paired baseline ChatGPT vs DeepSeek-R1 comparison on `APP_002–004` (`Runs 1–2`) & `APP_001` (`Runs 3–4`) with 10 total screenshots archived (`8` initial + `2` completion). | `evidence/live_browser_runs.json` |

---

## 5. Productivity, Multi-Criterion Rubric Scoring & Honesty Statement

- **Baseline Manual Underwriting Time (Domain Assumption / Estimate):** In PaySphere's manual triage workflow (~500 applications/month), human officers spend an estimated ~12–15 minutes per packet cross-reading the 4 documents and checking subtle digit transpositions (**weighted rubric score: `2.50 / 5.00`**).
- **Measured System Speed & Quality (`v1.2`):** Local Python triage across all 50 packets completes in `80.45 ms` (`~1.61 ms`/packet) in `deterministic_python_fallback` mode; live browser sessions averaged `11.64 s` single-packet on ChatGPT and `13.43–25.39 s` per batch on DeepSeek-R1, after which an officer reviews the pre-flagged packet in ~3 estimated minutes (**weighted rubric score: `4.80 / 5.00`** — full 5-criterion rubric table documented in [docs/02_validation_and_benchmark.md](02_validation_and_benchmark.md)).
- **Unverified / Excluded Python HTTP API Metrics:** Automated Python HTTP API latency distributions (`p50`/`p95`), per-token API dollar costs, and stochastic JSON variance across 10 Python HTTP API runs were **not executed in this environment** because no API keys exist in `.env`. Live browser experiments (`10/10` ChatGPT `APP_001` + `30/30` DeepSeek-R1 `APP_001–030`) and mocked HTTP extraction behavior (`tests/test_extraction.py`) are verified directly.
