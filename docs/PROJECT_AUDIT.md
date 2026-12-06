# Phase 1 — Complete Repository Audit (`PaySphere-KYC-Prompt-Engineering`)

**Project:** PaySphere – KYC & Loan Document Summary Assistant (Case Study No. 67 – Variant B)  
**Student:** Prince Singh (Roll No: `150096725168`, ITM Skills University)  
**Audit Date:** December 6, 2026  
**Repository:** `https://github.com/PRINCE7021/PaySphere-KYC-Prompt-Engineering` (Initial baseline audited at Commit `47edfca`)

> **Post-Audit Status (Resolved):** All 7 architectural and methodological gaps identified in this Phase 1 audit have been implemented (`src/pii_scrubber.py`, `src/llm_client.py`, `src/fact_extraction.py`, `src/validation.py`, `src/model_comparison.py`, `.env.example`, `tests/`, and harmonized docs). Live Python API runs remain cleanly marked `NOT_EXECUTED_API_UNAVAILABLE` until `.env` keys are configured.

---

## 1. Executive Audit Summary

The existing repository contains a reproducible Faker synthetic dataset (`50` merchant packets + ground truth), clear documentation, live browser test evidence on ChatGPT and DeepSeek-R1, an interactive viva demo script, and a clean 3-page monochrome PDF report.  
However, a deep technical audit shows that **the Python pipeline currently relies exclusively on deterministic regex extraction** rather than connecting an actual configurable LLM API client to the documented Prompt Library, and lacks modular separation, automated unit tests (`tests/`), `.env.example`, and an honest separation between deterministic Python repeatability checks and actual LLM API reliability testing.

---

## 2. Current Architecture & Existing Functionality (Observed)

| Component | File(s) Inspected | Observed Implementation | Status |
| :--- | :--- | :--- | :--- |
| **Synthetic Data** | `src/generate_synthetic_data.py`, `data/synthetic_applications/` (`100` files), `data/ground_truth_manifest.json` | Deterministic `Faker("en_IN")` generator (`seed=42`) producing `50` `.json` and `50` `.txt` packets (`32` clean, `18` defective with `ERROR_PLAN` across `10` error tags). Zero real PII. | **Working — Preserve** |
| **4-Stage Pipeline** | `src/pipeline.py` (739 lines) | Monolithic script implementing Stage 1 regex PII scrub, Stage 2 regex/string fact extraction, Stage 3 completeness & 5 cross-document checks, and Stage 4 summary + `PENDING_OFFICER_SIGN_OFF` lock (`validate_stage_4`). | **Needs Modularization & Real LLM Integration** |
| **Benchmarking** | `src/evaluate_benchmark.py` (242 lines) | Evaluates `v1.0`/`v1.1`/`v1.2` across `30` cases (`scored_30_cases.csv`), aggregates `50`-case failure counts (`validation_metrics.json`), and runs `10` local determinism checks on `APP_001`. | **Needs Separation of Deterministic vs. LLM Runs** |
| **Viva Demo** | `src/viva_demo.py` (198 lines) | Interactive & CLI demo testing custom INR variance tolerance (`0%` vs `5%` vs `20%`) on `APP_001`–`APP_050` while preserving HITL lock. | **Working — Connect to Modular Pipeline** |
| **Prompt Library** | `prompts/prompt_library.md` | Documents `v1.0`, `v1.1`, `v1.2` prompts with all 6 building blocks and `[placeholders]`, plus unified benchmark prompt. **Not loaded by Python code.** | **Disconnected from Code** |
| **Live Evidence** | `evidence/live_browser_runs.json`, `evidence/screenshots/` (`8` PNGs) | Historical manual browser sessions on ChatGPT (`Auto`) and DeepSeek-R1 (`DeepThink`) for `APP_001`–`APP_004`. | **Valid Historical Manual Experiments** |
| **Docs & Report** | `docs/01–03.md`, `notes/*.md`, `report/PaySphere_CaseStudy67_Report.{md,pdf}`, `README.md` | Comprehensive write-ups and 3-page monochrome PDF (`pypdf` verified). | **Needs Alignment After Code Upgrades** |

---

## 3. Specific Gaps, Bugs, Risks & Discrepancies Identified

1. **Deterministic Extraction vs. Actual LLM Inference:**
   - `src/pipeline.py` (`run_stage_2`) extracts fields purely via regex (`_extract_field`, `_parse_inr`)—there is **no LLM client (`src/llm_client.py`)**, no `.env.example`, and no API error/unavailable handling.
   - `prompts/prompt_library.md` is purely static Markdown and is never loaded, formatted, or sent to any model by Python.
2. **Conflated Reliability Reporting:**
   - `docs/02_validation_and_benchmark.md` and `report/PaySphere_CaseStudy67_Report.md` combine `8` deterministic local Python runs (`0.277 ms`) with `2` manual browser runs (`ChatGPT` + `DeepSeek-R1`) and present them as `"10-Run Reliability"`. Deterministic Python repeatability (`SHA-256` identical by definition) must be kept strictly separate from **actual LLM API reliability testing** (or honestly labeled `NOT_EXECUTED_API_UNAVAILABLE` if no API key is configured).
3. **PII Scrubbing Coverage Gaps (`Stage 1`):**
   - `run_stage_1` handles `Applicant Contact Name`, `Applicant Email`, `Applicant Phone`, and `Applicant Tax Ref` line prefixes plus basic `EMAIL_PATTERN`, `PHONE_PATTERN`, `PAN_PATTERN`, and `AADHAAR_PATTERN`.
   - It lacks coverage for alternative formats (e.g., `+91` landline/10-digit contiguous numbers without hyphen, `email:` / `mobile:` / `UPI ID` labels, bank account numbers like `Account No: 123456789012`, IFSC codes, or unexpected PII fields such as `Director Name` / `Authorized Signatory`). Also, regex alone cannot guarantee 100% PII removal on arbitrary free text—this limitation must be explicitly tested and documented.
4. **Missing Per-Field Provenance & Granular Extraction Metadata (`Stage 2`):**
   - `Stage 2` currently outputs bare values without per-field `source_document`, `source_evidence`, `extraction_status`, `confidence`, or explicit `extraction_method` (`llm_api` vs. `deterministic_python_fallback`), and blends Bank Statement & NACH Mandate under one `bank_statement_summary` dict without separate logical clarity.
5. **Missing Automated Test Suite (`tests/`):**
   - `pytest` is missing from `requirements.txt` / environment, and zero unit/integration tests exist in `tests/` to verify PII edge cases, null preservation, cross-document comparison edge cases, validation gate halts, and evaluator scoring.
6. **Missing Expected Output & Documentation Artifacts:**
   - Missing `outputs/reliability_10_runs.csv`, `outputs/completeness_report.csv`, `outputs/model_comparison.csv`, `.env.example`, `docs/ARCHITECTURE.md`, `docs/TESTING_REPORT.md`, `docs/RESPONSIBLE_AI.md`, and `notes/VIVA_PREPARATION.md`.
   - OCR limitation (that scanned PDFs/images are **not** supported) should be stated even more explicitly in `docs/RESPONSIBLE_AI.md` and `README.md`.
7. **Environment Availability Check:**
   - Checked safely via `bool(os.environ.get(...))`: no `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, or local `ollama` binary is configured in this environment. Therefore, live Python LLM API runs must degrade gracefully (`API_UNAVAILABLE` / `NOT_EXECUTED_API_UNAVAILABLE`) unless the user provides credentials in `.env`, without ever fabricating LLM responses or latency.

---

## 4. Prioritized Improvement & Modification Plan

| Priority | Action | Files Added / Modified |
| :---: | :--- | :--- |
| **1** | Create secure environment template & update dependencies (`requests`, `python-dotenv`, `pytest` optional/documented) while keeping `.gitignore` strict on `.env`. | `.env.example`, `requirements.txt` |
| **2** | Build modular `src/pii_scrubber.py` supporting multi-format PII detection (emails, phones, PAN, Aadhaar, UPI, unmasked bank account/IFSC, signatory/owner names) + hard Gate 1 verification. | `src/pii_scrubber.py` |
| **3** | Expand `prompts/prompt_library.md` with reusable templates for all 9 requested subtasks + `v1.0`/`v1.1`/`v1.2` chained stage templates, machine-readable markers, and strict negative constraints. | `prompts/prompt_library.md` |
| **4** | Build modular `src/llm_client.py` (configurable OpenAI-compatible HTTP client + `.env` loader + prompt loader + retry/error handling + clear `API_UNAVAILABLE` status). | `src/llm_client.py` |
| **5** | Build `src/fact_extraction.py` and `src/validation.py` implementing Stage 2 (LLM extraction with explicit deterministic fallback & per-field evidence/provenance) and Stage 3/4 completeness, 5-pair cross-document checks (`MATCH`, `DISCREPANCY_FLAGGED`, `UNVERIFIABLE_MISSING_DATA`, `MISSING_MANDATORY_FIELD`), and hard `PENDING_OFFICER_SIGN_OFF` gate. | `src/fact_extraction.py`, `src/validation.py`, `src/pipeline.py` |
| **6** | Build `src/model_comparison.py` and upgrade `src/evaluate_benchmark.py` + `src/viva_demo.py` to generate `outputs/completeness_report.csv`, `outputs/reliability_10_runs.csv`, and `outputs/model_comparison.csv` cleanly separating Python determinism vs. LLM API runs vs. historical browser runs. | `src/model_comparison.py`, `src/evaluate_benchmark.py`, `src/viva_demo.py` |
| **7** | Add comprehensive automated unit & integration tests (`unittest` compatible, plus runnable via `pytest` if installed) covering PII, extraction, validation, pipeline gates, and evaluation. | `tests/test_pii.py`, `tests/test_extraction.py`, `tests/test_validation.py`, `tests/test_pipeline.py`, `tests/test_evaluation.py` |
| **8** | Update/create `docs/ARCHITECTURE.md`, `docs/TESTING_REPORT.md`, `docs/RESPONSIBLE_AI.md`, `notes/VIVA_PREPARATION.md`, `README.md`, and recompile the 2–3 page monochrome PDF (`report/PaySphere_CaseStudy67_Report.{md,pdf}`) matching actual executable outputs 100%. | `docs/`, `notes/VIVA_PREPARATION.md`, `README.md`, `report/`, `src/generate_report_pdf.py` |
