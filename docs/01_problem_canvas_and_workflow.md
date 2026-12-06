# Problem Canvas & 4-Stage Workflow Map — PaySphere (Case Study No. 67, Variant B)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II)  
**Domain & Scale:** PaySphere Digital Lending & Payments, Bengaluru — 500 merchant onboarding packets/month

---

## 1. Completed Problem Canvas

| Canvas Dimension | Specification for PaySphere (Bengaluru) — Variant B |
| :--- | :--- |
| **User** | PaySphere KYC & Credit Onboarding Officers (and Senior Underwriting Reviewers) in Bengaluru reviewing ~500 merchant loan packets per month. |
| **Input** | Multi-section merchant onboarding packets containing a **Main Application Form** plus three supporting attachments: **GST Certificate**, **Bank Statement Summary & NACH Mandate**, and **Business Registration Document (Udyam / Karnataka Shops & Est.)** (strictly synthetic/anonymised in this study). |
| **Output** | 1. Stage-gated structured JSON records (`outputs/all_50_summaries.json`)<br>2. Bulk completeness & cross-document discrepancy CSV (`outputs/completeness_and_failure_report.csv`)<br>3. Officer-ready review notes (`outputs/officer_notes/APP_XXX_note.txt`) locked at `approval_status: "PENDING_OFFICER_SIGN_OFF"`. |
| **Pain Point** | Officers currently read multi-page packets manually, leading to inconsistent review notes, delayed turnaround when mandatory KYC fields are missing, undetected numeric mismatches between the Main Form and attachments (e.g., inflated declared turnover vs. bank credits or NACH mandate loan/tenure drift), and no verifiable audit trail of AI checks. |
| **Success Measure** | - **100% cross-document mismatch detection** on turnover, loan amount, tenure, GSTIN, and registration ID<br>- **100% schema determinism** across repeated runs (`null` on missing fields, never `0`/guessed)<br>- **Zero AI auto-approvals or auto-rejections** (`PENDING_OFFICER_SIGN_OFF` enforced on 50/50 cases)<br>- Measurable reduction in per-application initial triage time. |
| **Risk** | - **PII Leakage:** Sending raw applicant names, emails, phones, or tax IDs to external LLMs.<br>- **Hallucination / Coercion:** LLM guessing or defaulting missing `[NOT PROVIDED]` values to `0` (`v1.0` failure mode).<br>- **Silent Subtle Mismatch:** Missing 1–2 digit transpositions in GSTIN/Registration IDs (`1068` vs `1086`).<br>- **Automation Bias:** Credit officers rubber-stamping AI output without verifying flagged evidence or human sign-off. |

---

## 2. Four-Stage Chained Workflow Map (Mermaid.js)

Legend: `([...])` Start / End | `[...]` Process | `{...}` Validation Gate / Decision | `[[...]]` Human Review Checkpoint

```mermaid
flowchart TD
    S(["Start: Merchant Onboarding Packet (.txt / .json)"]) --> P1["Stage 1: Anonymised Input Ingestion & PII Scrubbing"]
    P1 --> G1{"Gate 1: Zero Raw PII & All 4 Packet Sections Present?"}
    G1 -- "No (PII Leak or Missing Section)" --> H1[["Human Compliance Escalation: Fix Scrubbing / Packet"]]
    G1 -- "Yes (Sanitized Payload)" --> P2["Stage 2: Structured JSON Fact Extraction (Main Form vs Attachments)"]
    P2 --> G2{"Gate 2: Valid JSON Schema & Null-Preserved Types?"}
    G2 -- "No (Malformed JSON / Coerced Null)" --> H2[["Human / Retry Handler: Re-extract or Flag Parse Failure"]]
    G2 -- "Yes (Separated Form & Attachment JSON)" --> P3["Stage 3: KYC Completeness & 5 Cross-Document Variance Checks"]
    P3 --> G3{"Gate 3: Any Discrepancy or Missing Mandatory KYC?"}
    G3 -- "Yes (DISCREPANCY_FLAGGED / INCOMPLETE)" --> P4A["Stage 4A: Draft High/Medium Risk Summary + Action Items"]
    G3 -- "No (ALL_CHECKS_PASSED)" --> P4B["Stage 4B: Draft Low-Risk Clean Summary"]
    P4A --> G4{"Gate 4: Hard HITL Lock Check (PENDING_OFFICER_SIGN_OFF)?"}
    P4B --> G4
    G4 -- "Guardrail Violation (Auto-Decision Token)" --> H3[["System Halt: Block Output & Alert Engineering"]]
    G4 -- "Pass (AI Auto-Decision Prohibited)" --> HR[["Human-in-the-Loop: Credit Officer Reviews Note & Signs Off"]]
    HR --> E(["End: Audited Decision Logged by Human Officer"])
```

---

## 3. Justification for Each Stage & Human Checkpoint

| Stage / Checkpoint | Purpose & Engineering Justification |
| :--- | :--- |
| **Stage 1: PII Scrubbing & Gate 1** | Enforces privacy-by-design **before** any prompt reaches an LLM. Regex and field-level redaction strip applicant names, emails, phones, and tax references (`[REDACTED_*]`), while preserving business-level figures and registration IDs needed for underwriting verification. |
| **Stage 2: Separated Fact Extraction & Gate 2** | Separating `main_form` from `attachments` eliminates the `v1.0` failure mode where flat schemas silently merged or overwrote conflicting numbers. Gate 2 enforces integer/null typing so absent fields (`[NOT PROVIDED]`) stay `null` rather than collapsing to `0`. |
| **Stage 3: Completeness & Cross-Document Audit & Gate 3** | Deterministic arithmetic verification complements LLM parsing by computing exact INR, percentage, and month variances across all 5 pairs (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`) and checking 9 mandatory KYC/form items. |
| **Stage 4 & Gate 4: Officer Note & HITL Lock** | Translates raw JSON findings into an auditable text brief (`outputs/officer_notes/`). Gate 4 runs a hard programmatic guardrail verifying `approval_status == "PENDING_OFFICER_SIGN_OFF"` and scanning for prohibited strings (`AUTO_APPROVED`, `AUTO_REJECTED`). |
| **Mandatory Human Officer Checkpoint (`[[...]]`)** | Lending decisions affect merchant livelihoods and carry regulatory accountability under RBI Digital Lending Guidelines. Therefore, AI performs structured triage and evidence highlighting only, while a human officer performs final reconciliation with the merchant and signs off. |
