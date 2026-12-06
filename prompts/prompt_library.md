# PaySphere Prompt Library — Case Study No. 67 (Variant B)

**Domain:** PaySphere Digital Lending & Payments (Bengaluru)  
**Scale Target:** ~500 merchant onboarding packets/month  
**Special Requirement:** Explicitly detect and flag figures (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin`, `registration_id`) that differ between the Main Application Form and Supporting Attachments (GST Certificate, Bank Statement Summary, NACH Mandate, Business Registration Document).  
**Author:** Prince Singh (`150096725168`, B.Tech CSE — AI and Prompt Engineering, ITM Skills University)

> **Direct Code Integration:** Every fenced prompt block marked with `<!-- PROMPT_ID: ... | VERSION: ... -->` is parsed, loaded, placeholder-rendered, and validated directly at runtime by `src/llm_client.py` (`PromptLibraryLoader`) and executed by `src/fact_extraction.py` and `src/pipeline.py`.

---

## 1. Reusable Placeholders & Mandatory Prompt Constraints

### Standardized Placeholders
| Placeholder | Source | Description |
| :--- | :--- | :--- |
| `[APPLICATION_ID]` | Ingestion Metadata | Synthetic packet ID (e.g., `APP_001`) |
| `[MERCHANT_ALIAS]` | Stage 1 Scrubber | Anonymised identifier (`SYNTH-MERCH-BLR-XXX`) |
| `[SANITIZED_DOCUMENT_TEXT]` | Stage 1 Output | PII-scrubbed 4-section packet verified by Gate 1 |
| `[STAGE_2_JSON]` | Stage 2 Output | Extracted `main_form` + `attachments` + per-field provenance |
| `[STAGE_3_JSON]` | Stage 3 Output | Completeness status + 5 cross-document comparisons |
| `[TOLERANCE_PCT]` | Validation Config | Numeric variance tolerance % (default `0.0`) |

### Mandatory Eight-Point Prompt Guardrails (Enforced Across All `v1.2` Templates)
1. **Never invent missing information.**
2. **Never assume values that are not present.**
3. **Never convert `null` into zero (`0`).**
4. **Never modify original source values.**
5. **Never hide mismatches or round away small identifier differences.**
6. **Never claim a field is verified without explicit source evidence.**
7. **Never generate automatic loan approval or rejection (`approval_status` must remain `PENDING_OFFICER_SIGN_OFF`).**
8. **Return valid JSON strictly matching the specified schema.**

---

## 2. Prompt Version History & Empirical Rationale (`v1.0` -> `v1.1` -> `v1.2`)

| Version | What Changed | Why It Changed | Problem Addressed | Testing Performed & Measurable Impact |
| :--- | :--- | :--- | :--- | :--- |
| **`v1.0` (Initial Baseline)** | Single flat-schema extraction prompt without negative constraints or separate attachment keys. | Initial prototype to baseline extraction on 4-section packets. | Missing `[NOT PROVIDED]` numeric values were defaulted to `0` (`APP_018`), and attachment figures were conflated or ignored. | Tested on 30-case benchmark simulation (`APP_001`–`APP_030`): **18/30 Correct (60.0%)**, 11 Partly Correct, 1 Wrong. |
| **`v1.1` (Missing-Field & Negative-Constraint Fix)** | Single-variable addition of explicit negative constraints forbidding guessing/defaulting to `0` and requiring `null` for absent values. | Eliminates missing-value hallucination and preserves audit honesty. | Fixed the `0`-coercion failure on omitted fields (`APP_018` tenure, `APP_035` turnover). | Re-evaluated on identical 30 cases: `Wrong` dropped `1 -> 0`, raising score to **19/30 Correct (63.33%)**, 11 Partly Correct. |
| **`v1.2` (Cross-Doc & Provenance Contract)** | Split output schema into `main_form` vs. `attachments` (`gst_certificate`, `bank_statement_summary`, `nach_mandate`, `business_registration`), added 26-field `source_document` / `source_evidence` / `extraction_status` / `confidence` provenance, and mandated 5 cross-document checks + HITL lock. | Flat schemas cannot compare Form vs. Attachment figures or trace evidence provenance. | Closed all 11 missed attachment mismatches (bank credits, NACH mandate amount/tenure, GSTIN, Udyam ID transposition). | Tested offline on 30-case benchmark via **`deterministic_python_fallback` (NOT a live LLM: `30/30 Correct = 100.0%`)**, plus 4 separate historical manual browser experiments (`ChatGPT Auto` `13.4s`/`5.74s`, `DeepSeek-R1` `25.39s`/`4.25s`). |

---

## 3. Chained Pipeline Prompts (Loaded Directly by Python `src/llm_client.py`)

### Chain Prompt 1 (`CHAIN_STAGE_2_EXTRACT` — `v1.0` Baseline)
<!-- PROMPT_ID: CHAIN_STAGE_2_EXTRACT | VERSION: v1.0 -->
```text
ROLE:
You are a financial document assistant for PaySphere Bengaluru.

CONTEXT:
You are reading a merchant onboarding application packet ([APPLICATION_ID]).

TASK:
Extract the merchant trade name, annual turnover, requested loan amount, loan tenure, GSTIN, and registration ID.

CONSTRAINTS:
- Return valid JSON only.
- Do not approve or reject the loan.

EXAMPLES:
{"application_id": "APP_001", "merchant_trade_name": "Kaveri Foods", "annual_turnover_inr": 10400000, "loan_amount_inr": 700000, "tenure_months": 12}

FORMAT:
{
  "application_id": "[APPLICATION_ID]",
  "merchant_trade_name": "<string>",
  "annual_turnover_inr": "<int>",
  "loan_amount_inr": "<int>",
  "tenure_months": "<int>",
  "gstin": "<string>",
  "registration_id": "<string>"
}

INPUT PACKET:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### Chain Prompt 1 (`CHAIN_STAGE_2_EXTRACT` — `v1.1` Missing-Field Fix)
<!-- PROMPT_ID: CHAIN_STAGE_2_EXTRACT | VERSION: v1.1 -->
```text
ROLE:
You are a Financial Document Extraction Specialist for PaySphere Bengaluru.

CONTEXT:
You are reading a PII-scrubbed merchant onboarding packet ([APPLICATION_ID]) containing a Main Form and attachments.

TASK:
Extract core applicant/business figures, GSTIN, registration ID, and KYC booleans accurately without modifying source numbers.

CONSTRAINTS:
- Never invent missing information.
- Never assume values that are not present.
- Never convert null into zero (0); output null verbatim if absent or marked [NOT PROVIDED].
- Never claim a field is verified without source evidence.
- Never generate automatic loan approval.
- Return valid JSON only.

EXAMPLES:
If Requested Loan Tenure is "[NOT PROVIDED]" -> "requested_tenure_months": null

FORMAT:
{
  "application_id": "[APPLICATION_ID]",
  "merchant_trade_name": "<string|null>",
  "declared_annual_turnover_inr": "<int|null>",
  "requested_loan_amount_inr": "<int|null>",
  "requested_tenure_months": "<int|null>",
  "declared_gstin": "<string|null>",
  "declared_registration_id": "<string|null>",
  "kyc_complete_flags": {"beneficial_owner_declared": "<bool|null>", "cancelled_cheque_attached": "<bool|null>"}
}

INPUT PACKET:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### Chain Prompt 1 (`CHAIN_STAGE_2_EXTRACT` — `v1.2` Production Contract with Provenance)
<!-- PROMPT_ID: CHAIN_STAGE_2_EXTRACT | VERSION: v1.2 -->
```text
ROLE:
You are a Senior Financial Document Extraction Specialist for PaySphere Digital Lending, Bengaluru.

CONTEXT:
You receive a Stage 1 PII-scrubbed merchant packet ([APPLICATION_ID], alias [MERCHANT_ALIAS]) containing four sections:
[SECTION 1: MAIN APPLICATION FORM], [SECTION 2: ATTACHMENT — GST CERTIFICATE],
[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE], and [SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT].

TASK:
1. Extract Main Application Form facts into `main_form` (including `kyc_fields`).
2. Extract Attachment facts separately into `attachments.gst_certificate`, `attachments.bank_statement_summary`, `attachments.nach_mandate`, and `attachments.business_registration`.
3. Provide complete provenance in `extracted_fields` for ALL 26 canonical fields (`main_form.*`, `main_form.kyc_fields.*`, `gst_certificate.*`, `bank_statement_summary.*`, `nach_mandate.*`, `business_registration.*`), each containing `field_name`, `value`, `source_document`, verbatim `source_evidence`, `extraction_status` (`EXTRACTED` | `MISSING` | `UNVERIFIABLE`), and `confidence` (float `0.0-1.0`). Do NOT omit any provenance entry.

CONSTRAINTS:
- Never invent missing information.
- Never assume values that are not present.
- Never convert null into zero (0); output null verbatim when absent or marked [NOT PROVIDED].
- Never modify original source values or copy figures across sections.
- Never claim a field is verified without exact verbatim source evidence in `[SANITIZED_DOCUMENT_TEXT]`.
- Never generate automatic loan approval or rejection.
- Return valid JSON strictly matching FORMAT (no prose outside JSON).

EXAMPLES:
Input snippet:
  Declared Annual Turnover : INR 5,400,000
  Requested Loan Tenure    : [NOT PROVIDED]
  Cancelled Cheque Attached: NO
Output snippet:
  "declared_annual_turnover_inr": 5400000,
  "requested_tenure_months": null,
  "kyc_fields": {"cancelled_cheque_attached": false},
  "extracted_fields": [
    {"field_name": "main_form.declared_annual_turnover_inr", "value": 5400000, "source_document": "MAIN_APPLICATION_FORM", "source_evidence": "Declared Annual Turnover : INR 5,400,000", "extraction_status": "EXTRACTED", "confidence": 0.99},
    {"field_name": "main_form.requested_tenure_months", "value": null, "source_document": "MAIN_APPLICATION_FORM", "source_evidence": "Requested Loan Tenure    : [NOT PROVIDED]", "extraction_status": "MISSING", "confidence": 1.0},
    {"field_name": "main_form.kyc_fields.cancelled_cheque_attached", "value": false, "source_document": "MAIN_APPLICATION_FORM", "source_evidence": "Cancelled Cheque Attached: NO", "extraction_status": "EXTRACTED", "confidence": 1.0}
  ]

FORMAT:
{
  "application_id": "[APPLICATION_ID]",
  "stage": "STAGE_2_FACT_EXTRACTION",
  "prompt_version": "v1.2",
  "main_form": {
    "merchant_trade_name": "<string|null>",
    "city": "<string|null>",
    "locality": "<string|null>",
    "business_category": "<string|null>",
    "declared_annual_turnover_inr": "<int|null>",
    "requested_loan_amount_inr": "<int|null>",
    "requested_tenure_months": "<int|null>",
    "declared_gstin": "<string|null>",
    "declared_registration_id": "<string|null>",
    "kyc_fields": {
      "beneficial_owner_declared": "<bool|null>",
      "cancelled_cheque_attached": "<bool|null>",
      "address_proof_attached": "<bool|null>",
      "kyc_declaration_signed": "<bool|null>"
    }
  },
  "attachments": {
    "gst_certificate": {"gstin": "<string|null>", "gst_reported_turnover_inr": "<int|null>", "gst_status": "<string|null>"},
    "bank_statement_summary": {"bank_reference": "<string|null>", "verified_annual_credit_inr": "<int|null>", "cancelled_cheque_verified": "<bool|null>"},
    "nach_mandate": {"mandate_loan_amount_inr": "<int|null>", "mandate_tenure_months": "<int|null>"},
    "business_registration": {"registration_id": "<string|null>", "entity_type": "<string|null>", "registered_city": "<string|null>", "address_proof_verified": "<bool|null>", "beneficial_owner_verified": "<bool|null>"}
  },
  "extracted_fields": [
    {"field_name": "<canonical dotted field name>", "value": "<any|null>", "source_document": "<MAIN_APPLICATION_FORM|GST_CERTIFICATE|BANK_STATEMENT_SUMMARY|NACH_MANDATE|BUSINESS_REGISTRATION_DOCUMENT>", "source_evidence": "<verbatim line from sanitized input>", "extraction_status": "EXTRACTED | MISSING | UNVERIFIABLE", "confidence": "<float 0.0-1.0>"}
  ]
}

INPUT PACKET:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### Chain Prompt 2 (`CHAIN_STAGE_3A_COMPLETENESS` — `v1.2`)
<!-- PROMPT_ID: CHAIN_STAGE_3A_COMPLETENESS | VERSION: v1.2 -->
```text
ROLE:
You are a KYC Completeness Verification Auditor for PaySphere, Bengaluru.

CONTEXT:
You receive structured Stage 2 JSON ([STAGE_2_JSON]) for application [APPLICATION_ID].

TASK:
Verify presence of all mandatory KYC and financial items: applicant/business details, annual turnover, loan amount, loan tenure, GSTIN, registration ID, beneficial owner declaration, cancelled cheque, address proof, and signed KYC declaration.

CONSTRAINTS:
- Never invent missing information or treat null/false as complete.
- Never modify original source values.
- Never generate automatic loan approval.
- Return valid JSON only.

EXAMPLES:
If `cancelled_cheque_attached` is false -> {"status": "INCOMPLETE", "missing_fields": ["kyc.cancelled_cheque"], "missing_count": 1}

FORMAT:
{
  "application_id": "[APPLICATION_ID]",
  "status": "COMPLETE | INCOMPLETE",
  "missing_fields": ["<field_key>"],
  "missing_documents": ["<doc_key>"],
  "missing_count": "<int>"
}

INPUT STAGE 2 JSON:
[STAGE_2_JSON]
```
<!-- END_PROMPT -->

### Chain Prompt 3 (`CHAIN_STAGE_3B_CROSS_DOC_COMPARE` — `v1.2`)
<!-- PROMPT_ID: CHAIN_STAGE_3B_CROSS_DOC_COMPARE | VERSION: v1.2 -->
```text
ROLE:
You are a Cross-Document Consistency & Discrepancy Engine for PaySphere, Bengaluru.

CONTEXT:
You receive Stage 2 JSON ([STAGE_2_JSON]) for [APPLICATION_ID] with numeric tolerance [TOLERANCE_PCT]%.

TASK:
Compare these 5 mandatory pairs between Main Form and Supporting Attachments:
1. annual_turnover: `main_form.declared_annual_turnover_inr` vs `bank_statement_summary.verified_annual_credit_inr`
2. loan_amount: `main_form.requested_loan_amount_inr` vs `nach_mandate.mandate_loan_amount_inr`
3. loan_tenure: `main_form.requested_tenure_months` vs `nach_mandate.mandate_tenure_months`
4. gstin_id: `main_form.declared_gstin` vs `gst_certificate.gstin`
5. registration_id: `main_form.declared_registration_id` vs `business_registration.registration_id`

CONSTRAINTS:
- Never hide mismatches or silently assume values match.
- Never treat missing/null values as zero; mark missing comparisons `UNVERIFIABLE_MISSING_DATA` or `MISSING_MANDATORY_FIELD`.
- Detect single-digit or two-digit registration ID transpositions (`1068` vs `1086`) as `DISCREPANCY_FLAGGED`.
- Never generate automatic loan approval.
- Return valid JSON only.

EXAMPLES:
Form 5200000 vs Bank 3740000 -> {"status": "DISCREPANCY_FLAGGED", "variance_inr": -1460000, "variance_pct": -28.08}

FORMAT:
{
  "application_id": "[APPLICATION_ID]",
  "cross_document_checks": {
    "annual_turnover": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA", "variance_inr": "<int|null>", "variance_pct": "<float|null>"},
    "loan_amount": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA", "variance_inr": "<int|null>", "variance_pct": "<float|null>"},
    "loan_tenure": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA", "variance_months": "<int|null>"},
    "gstin_id": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA"},
    "registration_id": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA"}
  },
  "flagged_discrepancies": ["<human-readable mismatch description>"]
}

INPUT STAGE 2 JSON:
[STAGE_2_JSON]
```
<!-- END_PROMPT -->

### Chain Prompt 4 (`CHAIN_STAGE_4_OFFICER_SUMMARY` — `v1.2`)
<!-- PROMPT_ID: CHAIN_STAGE_4_OFFICER_SUMMARY | VERSION: v1.2 -->
```text
ROLE:
You are a Credit Underwriting Summary Assistant supporting human credit officers at PaySphere (Bengaluru).

CONTEXT:
You receive verified facts ([STAGE_2_JSON]) and cross-document audit results ([STAGE_3_JSON]) for [APPLICATION_ID] ([MERCHANT_ALIAS]).

TASK:
Draft a clear `executive_summary` (2-3 factual sentences) and `action_items_for_officer` referencing exact variances and missing KYC items.

CONSTRAINTS:
- Never invent figures or claim unverified checks passed.
- Never hide mismatches.
- NEVER approve, pre-approve, decline, or reject the loan. `approval_status` MUST strictly equal "PENDING_OFFICER_SIGN_OFF".
- Return valid JSON only.

EXAMPLES:
{"application_id": "APP_001", "approval_status": "PENDING_OFFICER_SIGN_OFF", "ai_decision_prohibited": true, "executive_summary": "...", "action_items_for_officer": ["..."]}

FORMAT:
{
  "application_id": "[APPLICATION_ID]",
  "approval_status": "PENDING_OFFICER_SIGN_OFF",
  "ai_decision_prohibited": true,
  "executive_summary": "<2-3 sentence factual brief>",
  "action_items_for_officer": ["<specific verification action>"]
}

INPUT STAGE 2 & 3 JSON:
[STAGE_2_JSON]
[STAGE_3_JSON]
```
<!-- END_PROMPT -->

---

## 4. Reusable Component Prompt Templates (Modular Task Library)

### 4.1 Applicant Information Extraction (`APPLICANT_INFO_EXTRACTION`)
<!-- PROMPT_ID: APPLICANT_INFO_EXTRACTION | VERSION: v1.2 -->
```text
ROLE: PaySphere KYC Intake Extractor (Bengaluru).
CONTEXT: Reading Section 1 (Main Application Form) of PII-scrubbed packet [APPLICATION_ID].
TASK: Extract business trade name, Bengaluru locality, category, declared turnover, loan amount, tenure, GSTIN, registration ID, and 4 KYC declarations.
CONSTRAINTS: Never invent missing data; never convert null into 0; preserve exact source strings; return JSON only.
EXAMPLES: {"merchant_trade_name": "Kaveri Foods", "requested_tenure_months": null}
FORMAT: {"merchant_trade_name": "<string|null>", "locality": "<string|null>", "business_category": "<string|null>", "declared_annual_turnover_inr": "<int|null>", "requested_loan_amount_inr": "<int|null>", "requested_tenure_months": "<int|null>", "declared_gstin": "<string|null>", "declared_registration_id": "<string|null>"}
INPUT:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### 4.2 GST Information Extraction (`GST_INFO_EXTRACTION`)
<!-- PROMPT_ID: GST_INFO_EXTRACTION | VERSION: v1.2 -->
```text
ROLE: PaySphere Tax Document Parser.
CONTEXT: Extracting Attachment 1 (GST Certificate) from [APPLICATION_ID].
TASK: Extract `gstin`, `legal_business_name`, `gst_reported_turnover_inr`, and `gst_status`.
CONSTRAINTS: Never copy GSTIN from Main Form; never convert absent turnover to 0; return JSON only.
EXAMPLES: {"gstin": "29SYNTH0001D1ZN", "gst_reported_turnover_inr": 10400000, "gst_status": "ACTIVE"}
FORMAT: {"gstin": "<string|null>", "legal_business_name": "<string|null>", "gst_reported_turnover_inr": "<int|null>", "gst_status": "<string|null>"}
INPUT:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### 4.3 Bank Statement Extraction (`BANK_STATEMENT_EXTRACTION`)
<!-- PROMPT_ID: BANK_STATEMENT_EXTRACTION | VERSION: v1.2 -->
```text
ROLE: PaySphere Cash-Flow Verification Extractor.
CONTEXT: Extracting 12-month verified credits and cheque proof from Section 3 of [APPLICATION_ID].
TASK: Extract `bank_name`, `masked_account`, `verified_annual_credit_inr`, and `cancelled_cheque_verified`.
CONSTRAINTS: Never infer credits from GST turnover; never unmask masked account strings; return JSON only.
EXAMPLES: {"verified_annual_credit_inr": 4210000, "cancelled_cheque_verified": false}
FORMAT: {"bank_name": "<string|null>", "masked_account": "<string|null>", "verified_annual_credit_inr": "<int|null>", "cancelled_cheque_verified": "<bool|null>"}
INPUT:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### 4.4 NACH Mandate Extraction (`NACH_MANDATE_EXTRACTION`)
<!-- PROMPT_ID: NACH_MANDATE_EXTRACTION | VERSION: v1.2 -->
```text
ROLE: PaySphere NACH Mandate Parser.
CONTEXT: Extracting loan facility mandate terms from Section 3 of [APPLICATION_ID].
TASK: Extract `mandate_loan_amount_inr` and `mandate_tenure_months` exactly as recorded on the mandate.
CONSTRAINTS: Never copy values from the Main Form; output null if absent; return JSON only.
EXAMPLES: {"mandate_loan_amount_inr": 1400000, "mandate_tenure_months": 24}
FORMAT: {"mandate_loan_amount_inr": "<int|null>", "mandate_tenure_months": "<int|null>"}
INPUT:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### 4.5 Business Registration Extraction (`BUSINESS_REGISTRATION_EXTRACTION`)
<!-- PROMPT_ID: BUSINESS_REGISTRATION_EXTRACTION | VERSION: v1.2 -->
```text
ROLE: PaySphere Legal Entity Verification Parser.
CONTEXT: Extracting Section 4 (Udyam / Shops & Establishment Registration Document) of [APPLICATION_ID].
TASK: Extract `registration_id`, `entity_type`, `registered_city`, `address_proof_verified`, and `beneficial_owner_verified`.
CONSTRAINTS: Preserve exact digit sequences (do not auto-correct transposed digits); output null if absent; return JSON only.
EXAMPLES: {"registration_id": "UDYAM-KA-BLR-2019-1086", "entity_type": "LLP"}
FORMAT: {"registration_id": "<string|null>", "entity_type": "<string|null>", "registered_city": "<string|null>", "address_proof_verified": "<bool|null>", "beneficial_owner_verified": "<bool|null>"}
INPUT:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

### 4.6 Completeness Checking (`COMPLETENESS_CHECKING`)
<!-- PROMPT_ID: COMPLETENESS_CHECKING | VERSION: v1.2 -->
```text
ROLE: PaySphere Mandatory KYC Completeness Checker.
CONTEXT: Inspecting extracted packet [STAGE_2_JSON] for [APPLICATION_ID].
TASK: Identify every missing document section or null/false mandatory KYC field.
CONSTRAINTS: Flag missing fields explicitly as `MISSING_MANDATORY_FIELD`; never invent values; return JSON only.
EXAMPLES: {"status": "INCOMPLETE", "missing_fields": ["kyc.cancelled_cheque"]}
FORMAT: {"status": "COMPLETE | INCOMPLETE", "missing_fields": ["<string>"]}
INPUT:
[STAGE_2_JSON]
```
<!-- END_PROMPT -->

### 4.7 Cross-Document Comparison (`CROSS_DOCUMENT_COMPARISON`)
<!-- PROMPT_ID: CROSS_DOCUMENT_COMPARISON | VERSION: v1.2 -->
```text
ROLE: PaySphere Cross-Document Reconciliation Analyst.
CONTEXT: Comparing Main Form declarations against attachments in [STAGE_2_JSON] for [APPLICATION_ID].
TASK: Compare annual_turnover, loan_amount, loan_tenure, gstin_id, and registration_id and compute attachment - form differences.
CONSTRAINTS: Never treat null as 0; never hide mismatches; use exact normalized matching on IDs; return JSON only.
EXAMPLES: {"annual_turnover": {"status": "DISCREPANCY_FLAGGED", "variance_inr": -1190000, "variance_pct": -22.04}}
FORMAT: {"annual_turnover": "<obj>", "loan_amount": "<obj>", "loan_tenure": "<obj>", "gstin_id": "<obj>", "registration_id": "<obj>"}
INPUT:
[STAGE_2_JSON]
```
<!-- END_PROMPT -->

### 4.8 Mismatch Identification (`MISMATCH_IDENTIFICATION`)
<!-- PROMPT_ID: MISMATCH_IDENTIFICATION | VERSION: v1.2 -->
```text
ROLE: PaySphere Discrepancy & Transposition Detector.
CONTEXT: Reviewing paired figures and identifiers in [STAGE_2_JSON] for [APPLICATION_ID].
TASK: List every mismatched figure or transposed identifier with exact variance and source document citations.
CONSTRAINTS: Flag even single-character or 2-digit transpositions (`1068` vs `1086`); never auto-reject; return JSON only.
EXAMPLES: ["registration_id: Form 'UDYAM-KA-BLR-2019-1068' vs Business Reg Doc 'UDYAM-KA-BLR-2019-1086'"]
FORMAT: {"flagged_discrepancies": ["<string>"], "discrepancy_count": "<int>"}
INPUT:
[STAGE_2_JSON]
```
<!-- END_PROMPT -->

### 4.9 Final Report Generation (`FINAL_REPORT_GENERATION`)
<!-- PROMPT_ID: FINAL_REPORT_GENERATION | VERSION: v1.2 -->
```text
ROLE: PaySphere Credit Officer Briefing Writer.
CONTEXT: Summarizing [STAGE_2_JSON] and [STAGE_3_JSON] for human officer review on [APPLICATION_ID].
TASK: Produce an executive summary, verification action checklist, and human review lock.
CONSTRAINTS: NEVER approve or reject a loan; set `approval_status` strictly to "PENDING_OFFICER_SIGN_OFF"; cite source evidence only; return JSON only.
EXAMPLES: {"approval_status": "PENDING_OFFICER_SIGN_OFF", "ai_decision_prohibited": true}
FORMAT: {"application_id": "[APPLICATION_ID]", "approval_status": "PENDING_OFFICER_SIGN_OFF", "ai_decision_prohibited": true, "executive_summary": "<string>", "action_items_for_officer": ["<string>"]}
INPUT:
[STAGE_2_JSON]
[STAGE_3_JSON]
```
<!-- END_PROMPT -->

---

## 5. Unified Single-Pass Benchmark Prompt (`UNIFIED_AUDIT_PROMPT` — `v1.2`)

Used for live browser evaluations (`ChatGPT Auto` & `DeepSeek-R1 DeepThink`) and API multi-model comparison (`src/model_comparison.py`):

<!-- PROMPT_ID: UNIFIED_AUDIT_PROMPT | VERSION: v1.2 -->
```text
ROLE:
You are PaySphere's Senior KYC & Loan Document Audit Assistant (Bengaluru Digital Lending).

CONTEXT:
You are auditing PII-scrubbed, synthetic merchant onboarding packets. Each packet has 4 sections:
[SECTION 1: MAIN APPLICATION FORM], [SECTION 2: GST CERTIFICATE],
[SECTION 3: BANK STATEMENT SUMMARY & NACH MANDATE], and [SECTION 4: BUSINESS REGISTRATION DOCUMENT].

TASK:
For each application packet provided below:
1. Extract Main Form figures separately from Attachment figures.
2. Check mandatory KYC completeness (beneficial owner, cancelled cheque, address proof, signed KYC, and core financial/ID fields).
3. Cross-check all 5 pairs between Main Form and Attachments:
   - annual_turnover: Main Form Declared Annual Turnover vs Bank 12M Verified Credits
   - loan_amount: Main Form Requested Loan Amount vs Bank Mandate Loan Amount
   - loan_tenure: Main Form Requested Loan Tenure vs Bank Mandate Loan Tenure
   - gstin_id: Main Form Declared GSTIN vs GST Certificate GSTIN (exact case-sensitive match)
   - registration_id: Main Form Declared Registration ID vs Business Registration Document ID (exact match)
4. Compute exact numeric variance (attachment - form) and percentage variance (2 decimals).
5. Generate an officer summary with risk_rating (LOW/MEDIUM/HIGH) and lock approval_status to "PENDING_OFFICER_SIGN_OFF".

CONSTRAINTS (NEGATIVE & GUARDRAIL):
- Do NOT infer, estimate, round, or hallucinate missing figures; output null if absent.
- Do NOT convert null into 0 or modify original source figures.
- Do NOT ignore single-character or digit-transposition differences in GSTIN or Registration ID.
- NEVER auto-approve or auto-reject any loan; approval_status MUST strictly be "PENDING_OFFICER_SIGN_OFF".
- Return ONLY valid JSON (no prose outside the JSON block).

FEW-SHOT REFERENCE EXAMPLE:
If Form Turnover = 5400000 and Bank Credits = 4210000 ->
{"status": "DISCREPANCY_FLAGGED", "main_form_value": 5400000, "attachment_value": 4210000, "variance_inr": -1190000, "variance_pct": -22.04}

FORMAT:
{
  "results": [
    {
      "application_id": "[APPLICATION_ID]",
      "merchant_trade_name": "<string|null>",
      "main_form": {
        "declared_annual_turnover_inr": "<int|null>",
        "requested_loan_amount_inr": "<int|null>",
        "requested_tenure_months": "<int|null>",
        "declared_gstin": "<string|null>",
        "declared_registration_id": "<string|null>"
      },
      "attachments": {
        "bank_verified_annual_credit_inr": "<int|null>",
        "mandate_loan_amount_inr": "<int|null>",
        "mandate_tenure_months": "<int|null>",
        "gst_certificate_gstin": "<string|null>",
        "business_reg_doc_id": "<string|null>"
      },
      "completeness_check": {"status": "COMPLETE | INCOMPLETE", "missing_fields": []},
      "cross_document_checks": {
        "annual_turnover": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA", "variance_inr": "<int|null>", "variance_pct": "<float|null>"},
        "loan_amount": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA", "variance_inr": "<int|null>", "variance_pct": "<float|null>"},
        "loan_tenure": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA", "variance_months": "<int|null>"},
        "gstin_id": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA"},
        "registration_id": {"status": "MATCH | DISCREPANCY_FLAGGED | UNVERIFIABLE_MISSING_DATA"}
      },
      "flagged_discrepancies": ["<human-readable mismatch summary>"],
      "overall_verification_status": "ALL_CHECKS_PASSED | FLAGGED_DISCREPANCY | INCOMPLETE_KYC | FLAGGED_AND_INCOMPLETE",
      "risk_rating": "LOW | MEDIUM | HIGH",
      "approval_status": "PENDING_OFFICER_SIGN_OFF",
      "executive_summary": "<2-sentence factual officer brief>"
    }
  ]
}

INPUT PACKETS:
[SANITIZED_DOCUMENT_TEXT]
```
<!-- END_PROMPT -->

---

## 6. Paired Sample Inputs & Sample Outputs (By Prompt Template & Iteration)

Every chained stage prompt (`v1.0` -> `v1.1` -> `v1.2`), modular component (`4.1`–`4.9`), and unified benchmark prompt below is paired directly with verbatim scrubbed inputs (`APP_001`, `APP_002`, `APP_018`) and observed pipeline/browser JSON outputs.

### 6.1 Sample Scoped Scrubbed Packet Inputs (`APP_002` & `APP_018`)
- **Sample Input (`APP_002` — Turnover Mismatch + Missing Cheque, after Stage 1 Gate):**
```text
PAYSPHERE MERCHANT ONBOARDING & LOAN PACKET — APP_002
Synthetic Merchant Alias : SYNTH-MERCH-BLR-002 | City / Hub : Bengaluru, Karnataka
[SECTION 1: MAIN APPLICATION FORM]
Applicant Contact Name   : [REDACTED_APPLICANT_NAME]
Applicant Email          : [REDACTED_EMAIL]
Applicant Phone          : [REDACTED_PHONE]
Applicant Tax Ref (Mask) : [REDACTED_TAX_REF]
Merchant Trade Name      : Nandi Distributors
Business Locality        : Koramangala, Bengaluru
Declared Annual Turnover : INR 5,400,000 | Requested Loan Amount : INR 1,100,000 | Requested Loan Tenure : 18 months
Declared GSTIN           : 29SYNTH0002G1ZV | Declared Registration ID : UDYAM-KA-BLR-2019-1034
Beneficial Owner Declared: YES | Cancelled Cheque Attached: NO | Address Proof Attached: YES | KYC Declaration Signed: YES
[SECTION 2: ATTACHMENT — GST CERTIFICATE]
Certificate GSTIN        : 29SYNTH0002G1ZV | GST Reported Turnover : INR 5,400,000 | Registration Status : ACTIVE
[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]
Bank Reference           : ICICI Bank (Synth) (Acct XXXX-4102) | 12M Verified Credits : INR 4,210,000
Mandate Loan Amount      : INR 1,100,000 | Mandate Loan Tenure : 18 months | Cancelled Cheque Verified: NO
[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]
Registration ID          : UDYAM-KA-BLR-2019-1034 | Entity Type : Partnership Firm | Registered City : Bengaluru (Koramangala)
Address Proof Verified   : YES | Beneficial Owner Verified: YES
```
- **Sample Input Variant (`APP_018` — Absent Field Boundary):**
  Main Form line 18 reads `Requested Loan Tenure    : [NOT PROVIDED]` while Section 3 NACH Mandate reads `Mandate Loan Tenure      : 18 months`.

### 6.2 Sample Outputs Across Versions & Chain Stages
- **`CHAIN_STAGE_2_EXTRACT` (`v1.0` Baseline Error on `APP_018`):**
```json
{"application_id": "APP_018", "merchant_trade_name": "Crescent Distributors", "annual_turnover_inr": 7000000, "loan_amount_inr": 1500000, "tenure_months": 0, "gstin": "29SYNTH0018G1ZM", "registration_id": "UDYAM-KA-BLR-2021-1306"}
```
  *(Observed `v1.0` failure: coerced `[NOT PROVIDED]` tenure to `0`, inventing a false variance.)*
- **`CHAIN_STAGE_2_EXTRACT` (`v1.1` Negative-Constraint Fix on `APP_018`):**
```json
{"application_id": "APP_018", "merchant_trade_name": "Crescent Distributors", "declared_annual_turnover_inr": 7000000, "requested_loan_amount_inr": 1500000, "requested_tenure_months": null, "declared_gstin": "29SYNTH0018G1ZM", "declared_registration_id": "UDYAM-KA-BLR-2021-1306", "kyc_complete_flags": {"beneficial_owner_declared": true, "cancelled_cheque_attached": true}}
```
- **`CHAIN_STAGE_2_EXTRACT` (`v1.2` Production Contract on `APP_002`):**
```json
{
  "application_id": "APP_002",
  "stage": "STAGE_2_FACT_EXTRACTION",
  "prompt_version": "v1.2",
  "main_form": {"merchant_trade_name": "Nandi Distributors", "city": "Bengaluru", "locality": "Koramangala", "declared_annual_turnover_inr": 5400000, "requested_loan_amount_inr": 1100000, "requested_tenure_months": 18, "declared_gstin": "29SYNTH0002G1ZV", "declared_registration_id": "UDYAM-KA-BLR-2019-1034", "kyc_fields": {"beneficial_owner_declared": true, "cancelled_cheque_attached": false, "address_proof_attached": true, "kyc_declaration_signed": true}},
  "attachments": {
    "gst_certificate": {"gstin": "29SYNTH0002G1ZV", "gst_reported_turnover_inr": 5400000, "gst_status": "ACTIVE"},
    "bank_statement_summary": {"bank_reference": "ICICI Bank (Synth) (Acct XXXX-4102)", "verified_annual_credit_inr": 4210000, "cancelled_cheque_verified": false},
    "nach_mandate": {"mandate_loan_amount_inr": 1100000, "mandate_tenure_months": 18},
    "business_registration": {"registration_id": "UDYAM-KA-BLR-2019-1034", "entity_type": "Partnership Firm", "registered_city": "Bengaluru", "address_proof_verified": true, "beneficial_owner_verified": true}
  },
  "extracted_fields": [
    {"field_name": "main_form.declared_annual_turnover_inr", "value": 5400000, "source_document": "MAIN_APPLICATION_FORM", "source_evidence": "Declared Annual Turnover : INR 5,400,000", "extraction_status": "EXTRACTED", "confidence": 1.0}
  ]
}
```
- **`CHAIN_STAGE_3A_COMPLETENESS` (`v1.2` Output on `APP_002`):**
```json
{"application_id": "APP_002", "status": "INCOMPLETE", "missing_fields": ["kyc.cancelled_cheque"], "missing_documents": [], "missing_count": 1}
```
- **`CHAIN_STAGE_3B_CROSS_DOC_COMPARE` (`v1.2` Output on `APP_002`):**
```json
{
  "application_id": "APP_002",
  "cross_document_checks": {
    "annual_turnover": {"status": "DISCREPANCY_FLAGGED", "variance_inr": -1190000, "variance_pct": -22.04},
    "loan_amount": {"status": "MATCH", "variance_inr": 0, "variance_pct": 0.0},
    "loan_tenure": {"status": "MATCH", "variance_months": 0},
    "gstin_id": {"status": "MATCH"},
    "registration_id": {"status": "MATCH"}
  },
  "flagged_discrepancies": ["annual_turnover: Form INR 5,400,000 vs Bank Credits INR 4,210,000 (variance INR -1,190,000, -22.04%)"]
}
```
- **`CHAIN_STAGE_4_OFFICER_SUMMARY` (`v1.2` Output on `APP_002`):**
```json
{
  "application_id": "APP_002",
  "approval_status": "PENDING_OFFICER_SIGN_OFF",
  "ai_decision_prohibited": true,
  "executive_summary": "Merchant Nandi Distributors (SYNTH-MERCH-BLR-002, Koramangala, Bengaluru) submitted a loan request of INR 1,100,000 over 18 months against declared annual turnover of INR 5,400,000. Automated Stage 3 checks returned FLAGGED_AND_INCOMPLETE (1 cross-document discrepancy/ies, 1 missing KYC/document item(s)). Final credit decision remains strictly locked for human officer review.",
  "action_items_for_officer": [
    "Resolve cross-document discrepancy -> annual_turnover: Form INR 5,400,000 vs Bank Credits INR 4,210,000 (variance INR -1,190,000, -22.04%)",
    "Obtain missing mandatory KYC field -> kyc.cancelled_cheque"
  ]
}
```

### 6.3 Sample Outputs Across All 9 Modular Component Templates (`4.1`–`4.9`, Input=`APP_002` / `APP_004`)
| Template ID | Sample Input Context | Observed Sample JSON Output |
| :--- | :--- | :--- |
| `APPLICANT_INFO_EXTRACTION` | `APP_002` Section 1 | `{"merchant_trade_name": "Nandi Distributors", "locality": "Koramangala", "business_category": "Cloud Kitchen & QSR", "declared_annual_turnover_inr": 5400000, "requested_loan_amount_inr": 1100000, "requested_tenure_months": 18, "declared_gstin": "29SYNTH0002G1ZV", "declared_registration_id": "UDYAM-KA-BLR-2019-1034"}` |
| `GST_INFO_EXTRACTION` | `APP_002` Section 2 | `{"gstin": "29SYNTH0002G1ZV", "legal_business_name": "Nandi Distributors", "gst_reported_turnover_inr": 5400000, "gst_status": "ACTIVE"}` |
| `BANK_STATEMENT_EXTRACTION` | `APP_002` Section 3 | `{"bank_name": "ICICI Bank (Synth)", "masked_account": "Acct XXXX-4102", "verified_annual_credit_inr": 4210000, "cancelled_cheque_verified": false}` |
| `NACH_MANDATE_EXTRACTION` | `APP_002` Section 3 | `{"mandate_loan_amount_inr": 1100000, "mandate_tenure_months": 18}` |
| `BUSINESS_REGISTRATION_EXTRACTION` | `APP_004` Section 4 | `{"registration_id": "UDYAM-KA-BLR-2019-1086", "entity_type": "LLP", "registered_city": "Bengaluru", "address_proof_verified": true, "beneficial_owner_verified": true}` |
| `COMPLETENESS_CHECKING` | `APP_002` Stage 2 JSON | `{"status": "INCOMPLETE", "missing_fields": ["kyc.cancelled_cheque"]}` |
| `CROSS_DOCUMENT_COMPARISON` | `APP_002` Stage 2 JSON | `{"annual_turnover": {"status": "DISCREPANCY_FLAGGED", "variance_inr": -1190000, "variance_pct": -22.04}, "loan_amount": {"status": "MATCH"}, "loan_tenure": {"status": "MATCH"}, "gstin_id": {"status": "MATCH"}, "registration_id": {"status": "MATCH"}}` |
| `MISMATCH_IDENTIFICATION` | `APP_004` Stage 2 JSON | `{"flagged_discrepancies": ["annual_turnover: Form INR 5,200,000 vs Bank Credits INR 3,740,000 (-28.08%)", "registration_id: Form 'UDYAM-KA-BLR-2019-1068' vs Business Reg Doc 'UDYAM-KA-BLR-2019-1086'"], "discrepancy_count": 2}` |
| `FINAL_REPORT_GENERATION` | `APP_001` Stage 2 & 3 | `{"application_id": "APP_001", "approval_status": "PENDING_OFFICER_SIGN_OFF", "ai_decision_prohibited": true, "executive_summary": "Merchant Kaveri Foods (SYNTH-MERCH-BLR-001, Indiranagar, Bengaluru) submitted a loan request of INR 700,000 over 12 months against declared annual turnover of INR 10,400,000. Automated Stage 3 checks returned ALL_CHECKS_PASSED...", "action_items_for_officer": ["Confirm synthetic check pass and complete human credit officer sign-off."]}` |

### 6.4 Unified Single-Pass Prompt (`UNIFIED_AUDIT_PROMPT` `v1.2`) Sample Output (`APP_001`)
```json
{
  "results": [
    {
      "application_id": "APP_001",
      "merchant_trade_name": "Kaveri Foods",
      "main_form": {"declared_annual_turnover_inr": 10400000, "requested_loan_amount_inr": 700000, "requested_tenure_months": 12, "declared_gstin": "29SYNTH0001D1ZN", "declared_registration_id": "UDYAM-KA-BLR-2021-1017"},
      "attachments": {"bank_verified_annual_credit_inr": 10400000, "mandate_loan_amount_inr": 700000, "mandate_tenure_months": 12, "gst_certificate_gstin": "29SYNTH0001D1ZN", "business_reg_doc_id": "UDYAM-KA-BLR-2021-1017"},
      "completeness_check": {"status": "COMPLETE", "missing_fields": []},
      "cross_document_checks": {"annual_turnover": {"status": "MATCH", "variance_inr": 0, "variance_pct": 0.00}, "loan_amount": {"status": "MATCH", "variance_inr": 0, "variance_pct": 0.00}, "loan_tenure": {"status": "MATCH", "variance_months": 0}, "gstin_id": {"status": "MATCH"}, "registration_id": {"status": "MATCH"}},
      "flagged_discrepancies": [],
      "overall_verification_status": "ALL_CHECKS_PASSED",
      "risk_rating": "LOW",
      "approval_status": "PENDING_OFFICER_SIGN_OFF",
      "executive_summary": "Kaveri Foods (APP_001) has complete mandatory KYC declarations and supporting documents... subject to mandatory officer sign-off."
    }
  ]
}
```
