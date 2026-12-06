# PaySphere KYC & Loan Document Summary Assistant (Case Study No. 67 — Variant B)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II)  
**Domain & Scale:** PaySphere Digital Lending & Payments (Bengaluru) — 500 merchant onboarding packets/month

---

## Project Overview
PaySphere credit officers manually inspect multi-document merchant onboarding packets (Main Application Form + GST Certificate + Bank Statement Summary & NACH Mandate + Business Registration Document), causing inconsistent review summaries, delays from missing KYC items, and undetected discrepancies between application figures and attachments.

This repository delivers a **privacy-first, 4-stage chained prompt pipeline** with programmatic JSON validation gates, an empirically benchmarked prompt library (`v1.0 -> v1.1 -> v1.2`), live multi-model evaluation (**ChatGPT Free Fast Mode** vs. **DeepSeek-R1 DeepThink**), Responsible AI governance with a hard **Human-in-the-Loop (HITL)** approval lock, and a 50-packet synthetic audit answering *"Which onboarding checks fail most often?"*.

> **Zero Real PII / Zero Secrets:** All 50 merchant packets were generated strictly synthetically using Python `faker` (`seed=42`). No real Aadhaar, PAN, bank accounts, API keys, or secrets exist in this repository.

---

## 4-Stage Chained Architecture

```text
[Raw Synthetic Packet (.txt)]
   │
   ▼  Stage 1: Anonymised Input Ingestion & PII Scrubbing + Gate 1 (Zero raw PII patterns)
[Sanitized 4-Section Payload]
   │
   ▼  Stage 2: Separated JSON Fact Extraction (`main_form` vs `attachments`) + Gate 2 (`null` preserved)
[Structured Facts JSON]
   │
   ▼  Stage 3: 9-Item KYC Completeness & 5 Cross-Document Variance Checks + Gate 3
[Discrepancy & Completeness JSON]
   │
   ▼  Stage 4: Officer Review Note & Hard HITL Lock (`PENDING_OFFICER_SIGN_OFF`) + Gate 4
[Officer-Ready Brief + Human Officer Sign-Off]
```

### Cross-Document Discrepancies Explicitly Detected (`v1.2`)
1. **Annual Turnover:** `main_form.declared_annual_turnover_inr` vs. `bank_statement_summary.verified_annual_credit_inr` (exact INR & % variance)
2. **Loan Amount:** `main_form.requested_loan_amount_inr` vs. `bank_statement_summary.mandate_loan_amount_inr`
3. **Loan Tenure:** `main_form.requested_tenure_months` vs. `bank_statement_summary.mandate_tenure_months`
4. **GSTIN:** `main_form.declared_gstin` vs. `gst_certificate.gstin`
5. **Business Registration ID:** `main_form.declared_registration_id` vs. `business_registration.registration_id` (catches 2-digit transpositions such as `1068` vs `1086`)

---

## Key Evaluation Findings

### 1. Answer to Core Business Question: *"Which onboarding checks fail most often?"*
Across **50 synthetic Bengaluru merchant packets** (`32` clean = `64.0%`, `18` defective = `36.0%`, `26` total check failures):

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures |
| :---: | :--- | :---: | :---: | :---: |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** |

### 2. Prompt Engineering Iterations (`v1.0` -> `v1.1` -> `v1.2`) on 30-Case Audit
- **`v1.0` Baseline:** `18/30 Correct (60.0%)`, `11 Partly Correct`, `1 Wrong` (`APP_018` missing tenure coerced to `0`).
- **`v1.1` Negative-Constraint Fix:** `19/30 Correct (63.33%)`, `11 Partly Correct`, `0 Wrong` (added explicit constraint to emit `null` when absent).
- **`v1.2` Cross-Doc + JSON Contract:** **`30/30 Correct (100.0%)`**, `0 Partly Correct`, `0 Wrong` (`APP_018` tenure pair accurately labeled `UNVERIFIABLE_MISSING_DATA`).

### 3. Live Multi-Model Browser Comparison (ChatGPT `Auto` vs. DeepSeek-R1 `DeepThink`)
- **Run 1 (ChatGPT `Auto`, 3 tricky cases `APP_002/003/004`):** **`13.4 s`**, 100% check detection (15/15 cross-checks + missing cheque), strict JSON, `PENDING_OFFICER_SIGN_OFF`.
- **Run 2 (DeepSeek-R1 `DeepThink`, same 3 tricky cases):** **`25.39 s`** (`Thought for 10 seconds`), 100% check detection (15/15 cross-checks + missing cheque), strict JSON, `PENDING_OFFICER_SIGN_OFF`.
- **Runs 3 & 4 (Case #01 `APP_001` JSON Consistency):** ChatGPT **`5.74 s`** vs. DeepSeek-R1 **`4.25 s`** (`Thought for 1 second`) — both matched local `v1.2` output 100% (10/10 reliability when combined with 8 local pipeline runs).

---

## Repository Structure

```text
PaySphere-KYC-Prompt-Engineering/
├── README.md
├── requirements.txt
├── data/
│   ├── ground_truth_manifest.json          # Exact ground truth & 18 injected error definitions
│   └── synthetic_applications/             # 50 synthetic Bengaluru packets (.json & .txt)
├── src/
│   ├── generate_synthetic_data.py          # Faker-powered dataset generator (seed=42)
│   ├── pipeline.py                         # 4-stage pipeline + validation gates + HITL lock
│   ├── evaluate_benchmark.py               # 30-case audit, 50-case stats, 10-run determinism
│   ├── generate_report_pdf.py              # Monochrome ReportLab PDF compiler (3 pages)
│   └── viva_demo.py                        # Interactive live viva demo with dynamic tolerance
├── prompts/
│   └── prompt_library.md                   # v1.0, v1.1, v1.2 prompts (all 6 building blocks)
├── notes/
│   └── AI_Prompt_Engineering_Master_Notes.md  # Complete AI & Prompt Engineering study guide & viva Q&A
├── outputs/
│   ├── all_50_summaries.json               # Full Stage 1–4 outputs for all 50 packets
│   ├── completeness_and_failure_report.csv # Tabular 50-packet audit report
│   ├── scored_30_cases.csv                 # 30-case ground-truth scoring across v1.0/v1.1/v1.2
│   ├── validation_metrics.json             # Aggregated benchmark metrics & failure counts
│   └── officer_notes/                      # 50 individual officer review briefs (.txt)
├── docs/
│   ├── 01_problem_canvas_and_workflow.md   # Problem Canvas + Mermaid.js 4-stage workflow
│   ├── 02_validation_and_benchmark.md      # 30-case table, 10-run log, tool comparison, reflection
│   └── 03_responsible_ai_review.md         # Bias, privacy, HITL justification, Go/No-Go, disclosure
├── evidence/
│   ├── live_browser_runs.json              # Measured live ChatGPT & DeepSeek-R1 run records
│   └── screenshots/                        # 8 verified browser screenshots (prompts & JSON outputs)
└── report/
    ├── PaySphere_CaseStudy67_Report.md
    └── PaySphere_CaseStudy67_Report.pdf    # Monochrome 3-page narrative report
```

---

## Quick Setup & Reproduction

```bash
pip install -r requirements.txt
python3 src/generate_synthetic_data.py
python3 src/pipeline.py --prompt-version v1.2
python3 src/evaluate_benchmark.py
python3 src/generate_report_pdf.py
```

### Interactive Live Viva Demo (`src/viva_demo.py`)

Demonstrate any synthetic packet (`APP_001`–`APP_050`) with live PII-scrubbed Stage 1 output, separated `main_form` vs. `attachments` JSON, dynamic INR tolerance testing (`0%` vs `5%` vs custom `%`), and the hard `PENDING_OFFICER_SIGN_OFF` guardrail:

```bash
# Interactive viva prompt menu
python3 src/viva_demo.py

# Or run directly on a specific case with a custom INR variance tolerance
python3 src/viva_demo.py --app APP_002 --tolerance 0
python3 src/viva_demo.py --app APP_003 --tolerance 20
```

### Study Guide & Viva Preparation
- Read [notes/AI_Prompt_Engineering_Master_Notes.md](notes/AI_Prompt_Engineering_Master_Notes.md) for comprehensive AI & Prompt Engineering theory, architecture trade-offs, and viva Q&As tied directly to this codebase.

---

## Responsible AI & AI-Use Disclosure
- **Human-in-the-Loop (HITL):** AI auto-approval or auto-rejection is strictly blocked (`approval_status == "PENDING_OFFICER_SIGN_OFF"` on 50/50 packets).
- **Mandatory Disclosure:** Antigravity AI Agent (Gemini) assisted with code scaffolding, dataset generation automation, documentation formatting, and PDF generation; ChatGPT (OpenAI Free Tier) and DeepSeek-R1 (`DeepThink`) were evaluated live via built-in browser on PII-scrubbed synthetic inputs.
