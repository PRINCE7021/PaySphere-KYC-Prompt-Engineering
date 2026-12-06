# Complete Project Walkthrough & Viva Preparation Guide
## PaySphere KYC & Loan Document Summary Assistant (Case Study No. 67 — Variant B)

**Student Name:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II)  
**Domain & Scale:** PaySphere Digital Lending & Payments, Bengaluru (~500 merchant loan onboarding applications/month)  
**Canonical Report:** [`report/PaySphere_CaseStudy67_Report.pdf`](../report/PaySphere_CaseStudy67_Report.pdf)

> Use this guide as your end-to-end revision handbook before and during your live viva. Every function name, JSON field, prompt version, and metric below matches our verified repository codebase 100%.

---

## Part 1 — The Real-World Business Problem (What & Why)

### What PaySphere Does & How Onboarding Works
**PaySphere** is a Bengaluru-based digital lending and merchant payments platform that onboards roughly **500 merchant loan applications every month**. Whenever a Bengaluru merchant (such as a Kirana store, cloud kitchen, pharmacy, or electronics vendor) applies for credit, their packet arrives as **four separate documents**:
1. **Main Application Form:** What the merchant manually declares — trade name, locality, category, annual turnover (`declared_annual_turnover_inr`), requested loan amount (`requested_loan_amount_inr`), tenure (`requested_tenure_months`), GSTIN (`declared_gstin`), Business Registration ID (`declared_registration_id`), and 4 KYC declarations (`beneficial_owner_declared`, `cancelled_cheque_attached`, `address_proof_attached`, `kyc_declaration_signed`).
2. **Supporting Attachment 1 — GST Certificate:** Tax authority registration record (`gstin`, `legal_business_name`, `gst_reported_turnover_inr`, `gst_status`).
3. **Supporting Attachment 2 — Bank Statement Summary & NACH Mandate:** Bank-verified 12-month credit inflows (`verified_annual_credit_inr`), NACH mandate loan figure (`mandate_loan_amount_inr`), mandate tenure (`mandate_tenure_months`), and `cancelled_cheque_verified`.
4. **Supporting Attachment 3 — Business Registration Document (Udyam / Karnataka Shops & Est.):** Official `registration_id`, `entity_type`, `registered_city`, `address_proof_verified`, and `beneficial_owner_verified`.

### The 3 Manual Bottlenecks Solved by This Project
Before this system, human onboarding officers read every multi-page packet manually by eye, causing three operational problems:
1. **Slow & Inconsistent Triage (`12–15 minutes/packet`):** Reviewing 500 packets/month manually consumes **~100–125 officer hours/month**, and every officer formats review notes differently.
2. **Silent Form-vs-Attachment Drift:** Merchants frequently overstate annual turnover on the Main Form relative to verified 12-month bank credits, submit NACH mandates whose loan amount or tenure differs from the Form, or introduce 1–2 digit transpositions in Udyam/GST identifiers (`1068` vs. `1086`) that tired human eyes miss.
3. **PII Privacy & Hallucination Risk:** Simply pasting raw applications into a public chatbot leaks Personal Identifiable Information (PII), risks hallucinating missing numbers (e.g., turning blanks into `0`), leaves no audit log, and violates RBI governance if an AI attempts to auto-approve or auto-reject credit.

---

## Part 2 — Synthetic Data & Ground Truth Engineering ([`src/generate_synthetic_data.py`](../src/generate_synthetic_data.py))

Because real customer PII, Aadhaar/PAN records, bank accounts, passwords, or secrets must **never** be pasted into cloud LLMs or committed to Git, we built a deterministic synthetic data generator (`generate_dataset()`) using Python `faker` (`Faker("en_IN")`, `Faker.seed(42)`, `random.Random(42)`).

### How the 50 Merchant Packets Were Constructed
- **Output Formats:** Produces `50` structured JSON files (`APP_001.json`–`APP_050.json`) and `50` realistic 4-section text packets (`APP_001.txt`–`APP_050.txt`) in [`data/synthetic_applications/`](../data/synthetic_applications) spanning `12` Bengaluru localities (`BENGALURU_LOCALITIES`: Indiranagar, Koramangala, Whitefield, Jayanagar, etc.) and `8` merchant categories (`BUSINESS_CATEGORIES`).
- **Strictly Zero Real PII:** Dummy contact details use `.invalid` emails (`synth.merchant001@example.invalid`), reserved test phones (`+91-90000-10001`), masked tax tokens (`SYNTH0001X`), and synthetic IDs (`29SYNTH0001D1ZN`, `UDYAM-KA-BLR-2021-1017`).
- **Exact Clean vs. Defective Split (`ERROR_PLAN`):**
  - **32 Clean Packets (`64.0%`):** Every figure and KYC document matches across all 4 sections (e.g., `APP_001` Kaveri Foods).
  - **18 Defective Packets (`36.0%`):** Injected deterministically via `ERROR_PLAN` (`{2, 3, 4, 7, 9, 11, 13, 15, 18, 20, 22, 25, 28, 31, 35, 39, 43, 47}`) carrying **26 total check failures** across `10` error tags:
    - `turnover_mismatch` (9 cases, -22% to -40% bank drop)
    - `loan_amount_mismatch` (4 cases, ±INR 2L–4L)
    - `tenure_mismatch` (3 cases, e.g. 12 vs 24 months)
    - `reg_id_mismatch` (2 cases, digit swap: `APP_004` `1068` vs `1086`, `APP_028` `1476` vs `1467`)
    - `gstin_mismatch` (2 cases: `APP_015`, `APP_043`)
    - Missing KYC / Form fields across 6 packets (`missing_cancelled_cheque`, `missing_address_proof`, `missing_beneficial_owner`, `null_tenure_field` on `APP_018`, `null_turnover_field` on `APP_035`).
- **Deterministic Answer Key ([`data/ground_truth_manifest.json`](../data/ground_truth_manifest.json)):** Records every packet's `expected_figures`, `has_injected_error`, `error_tags`, and `injected_details` so `evaluate_benchmark.py` can grade outputs objectively.

---

## Part 3 — Inside the 4-Stage Chained Pipeline ([`src/pipeline.py`](../src/pipeline.py))

Instead of one brittle mega-prompt, `process_single_application(raw_text, application_id, prompt_version="v1.2")` chains **four isolated stages**, each guarded by a post-stage validation gate that raises `ValidationGateError` if any contract breaks:

### Stage 1: Anonymised Input Ingestion & PII Scrubbing (`scrub_pii` → `verify_pii_gate` in `src/pii_scrubber.py`)
- **What Happens:** Reads raw `.txt` packet, extracts `merchant_alias` (`SYNTH-MERCH-BLR-XXX`), and scrubs contact/director/owner/signatory names, emails, multi-format Indian phones, PAN/Aadhaar patterns, UPI handles, unmasked bank accounts, and IFSC codes into `[REDACTED_*]` tokens while keeping commercial fields.
- **Validation Gate 1 (`verify_pii_gate`):**
  1. Confirms `scrubbing_verified is True`.
  2. Raises `PIIGateError` if ANY email, phone, PAN, Aadhaar, or UPI match survives inside `sanitized_document_text`.
  3. Confirms all 4 required document sections (`MAIN_APPLICATION_FORM`, `GST_CERTIFICATE`, `BANK_STATEMENT_SUMMARY`, `BUSINESS_REGISTRATION_DOCUMENT`) are present.

### Stage 2: Separated JSON Fact Extraction & Evidence Grounding (`extract_facts` → `validate_stage_2`)
- **What Happens:** Under `--mode auto | llm`, loads `CHAIN_STAGE_2_EXTRACT` from `prompts/prompt_library.md` via `PromptLibraryLoader` and calls `LLMClient` (`llm_api`), or runs `extract_deterministic()` (`deterministic_python_fallback`) offline. Facts are partitioned into `main_form` and `attachments` (`gst_certificate`, `bank_statement_summary`, `nach_mandate`, `business_registration`), keeping absent fields strictly `None` (`null`) in `v1.1`/`v1.2` (`0` only in `v1.0`).
- **Strict Provenance & Evidence Gate 2 (`validate_stage_2` + `_validate_and_ground_llm_evidence`):** Rejects incomplete schemas or missing 26-field provenance (`source_document`, `source_evidence`, `extraction_status`, `confidence`) before Stage 3 (`ValidationGateError` under `mode="llm"`, `INVALID_LLM_STAGE2_FALLBACK_USED` under `mode="auto"`), verifies every cited evidence line against `sanitized_document_text` (downgrading unsupported claims to `UNVERIFIABLE` / `None`), and enforces numeric/bool/null typing.

### Stage 3: Completeness & 5-Pair Cross-Document Audit (`run_stage_3` → `validate_stage_3`)
- **What Happens:**
  1. **9 Mandatory KYC Completeness Checks:** Inspects 5 core form fields (`declared_annual_turnover_inr`, `requested_loan_amount_inr`, `requested_tenure_months`, `declared_gstin`, `declared_registration_id`) plus 4 verified KYC items (`kyc.beneficial_owner_declaration`, `kyc.cancelled_cheque`, `kyc.address_proof`, `kyc.signed_declaration`). Outputs `COMPLETE` or `INCOMPLETE` + exact `missing_fields`.
  2. **5 Cross-Document Pair Comparisons (`cross_document_checks`):** Uses `_check_numeric_pair()` (`diff = att_val - form_val`, `variance_pct = round((diff / form_val) * 100.0, 2)`) and exact string equality:
     - `annual_turnover`: `main_form.declared_annual_turnover_inr` vs. `bank_statement_summary.verified_annual_credit_inr`
     - `loan_amount`: `main_form.requested_loan_amount_inr` vs. `bank_statement_summary.mandate_loan_amount_inr`
     - `loan_tenure`: `main_form.requested_tenure_months` vs. `bank_statement_summary.mandate_tenure_months`
     - `gstin_id`: `main_form.declared_gstin` vs. `gst_certificate.gstin`
     - `registration_id`: `main_form.declared_registration_id` vs. `business_registration.registration_id`
  3. Classifies overall status as `ALL_CHECKS_PASSED`, `FLAGGED_DISCREPANCY`, `INCOMPLETE_KYC`, or `FLAGGED_AND_INCOMPLETE`.
- **Validation Gate 3 (`validate_stage_3`):** Confirms all 5 check keys exist and every check status belongs strictly to `{"MATCH", "DISCREPANCY_FLAGGED", "UNVERIFIABLE_MISSING_DATA"}`.

### Stage 4: Officer Summary Brief & Hard HITL Lock (`run_stage_4` → `validate_stage_4`)
- **What Happens:**
  - Computes objective `risk_rating` from `issue_total = comp["missing_count"] + len(discs)`:
    - `0` issues → `"LOW"` (`READY_FOR_OFFICER_SIGN_OFF`)
    - `1` issue → `"MEDIUM"` (`OFFICER_VERIFICATION_AND_CLARIFICATION_REQUIRED`)
    - `2+` issues → `"HIGH"` (`ESCALATE_TO_SENIOR_UNDERWRITER_HOLD`)
  - Builds `executive_summary`, ordered `action_items_for_officer`, and renders human-readable notes in `outputs/officer_notes/APP_XXX_note.txt` (`format_officer_note()`).
- **Validation Gate 4 (`validate_stage_4`):** Hard-enforces `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited is True`, and scans serialized JSON for any forbidden string in `PROHIBITED_DECISION_STRINGS` (`AUTO_APPROVED`, `LOAN_APPROVED`, `APPROVED_BY_AI`, `AUTO_REJECTED`, `APPLICATION_REJECTED`, `REJECTED_BY_AI`).

---

## Part 4 — Prompt Engineering Evolution ([`prompts/prompt_library.md`](../prompts/prompt_library.md))

### The 6 Reusable Building Blocks & Placeholders
Every prompt in [`prompts/prompt_library.md`](../prompts/prompt_library.md) uses `[APPLICATION_ID]`, `[MERCHANT_ALIAS]`, `[RAW_DOCUMENT_TEXT]`, `[SANITIZED_DOCUMENT_TEXT]`, `[STAGE_2_JSON]`, and `[STAGE_3_JSON]` across all 6 blocks:
1. **Role:** Sets domain identity (*Senior Financial Document Extraction Specialist*).
2. **Context:** Describes PaySphere Bengaluru (500 packets/month) and the 4-section packet layout.
3. **Task:** Breaks extraction, 9-item completeness checking, 5-pair comparison, variance math, and officer note drafting into numbered steps.
4. **Constraints:** Mixes formatting rules with **explicit negative constraints** (*"Do NOT infer, estimate, round, or hallucinate missing figures; output `null` if absent"* and *"NEVER auto-approve or auto-reject"*).
5. **Examples:** Provides a few-shot anchor (`5400000` vs `4210000` → `variance_inr: -1190000`, `variance_pct: -22.04`) locking sign direction (`attachment - form`).
6. **Format:** Defines exact JSON keys and allowed status enums.

### Single-Variable Iteration Progression (30-Case Audit — `deterministic_python_fallback`, NOT Live LLM)

| Version | Single-Variable Change | Root Failure Eliminated | 30-Case Audit Score |
| :--- | :--- | :--- | :---: |
| **`v1.0` (Baseline)** | Flat JSON schema, no negative constraints | Coerced `[NOT PROVIDED]` tenure (`APP_018`) to `0` (`Wrong`); missed Bank/Mandate/ID pairs (`11 Partly Correct`). | **18/30 (`60.0%`, `55.49 ms`)**, 11 Partly Correct, 1 Wrong |
| **`v1.1` (Negative Constraint)** | Added explicit `null` constraint banning `0`-defaulting | Eliminated `0`-coercion hallucination on `APP_018` (`Wrong` dropped from `1` to `0`). | **19/30 (`63.33%`, `53.55 ms`)**, 11 Partly Correct, 0 Wrong |
| **`v1.2` (Split Namespaces + 5 Checks + Provenance)** | Split `main_form` vs `attachments` + mandated all 5 variance pairs + 26-field provenance | Caught 100% of turnover drops, mandate loan/tenure drift, GSTIN mismatches, and 2-digit Udyam transpositions offline. | **30/30 (`100.0%` via `deterministic_python_fallback`, `80.45 ms`)**, 0 Partly Correct, 0 Wrong |

---

## Part 5 — Live Multi-Model Testing: ChatGPT vs. DeepSeek-R1 ([`evidence/live_browser_runs.json`](../evidence/live_browser_runs.json))

Using our unified `v1.2` benchmark prompt strictly on **Stage 1 PII-scrubbed packets** (Temporary Chat OFF so live history stays open for viva inspection), we executed 4 clean prompts across both platforms:
- **Runs 1 & 2 (3 Tricky Mismatch Packets: `APP_002`, `APP_003`, `APP_004`):** Tested turnover mismatch + missing cheque (`APP_002`), loan amount + tenure mismatch (`APP_003`), and turnover mismatch + `1068` vs `1086` Udyam transposition (`APP_004`).
- **Runs 3 & 4 (Case #01 Consistency Check: `APP_001`):** Verified deterministic JSON schema match on clean Kaveri Foods.

| Criterion | Fast Model: ChatGPT (`Auto`, Free Tier, Think OFF) | Reasoning Model: DeepSeek-R1 (`DeepThink` ON) |
| :--- | :--- | :--- |
| **Accuracy** | **100%** (`15/15` cross-checks + `1/1` missing cheque on 3 cases; `5/5` on `APP_001`). Caught `1068`/`1086`. | **100%** (`15/15` cross-checks + `1/1` missing cheque on 3 cases; `5/5` on `APP_001`). Verified `-22.037% → -22.04%` in reasoning block. |
| **Context Window** | ~32K–128K tokens (Free web tier); easily fit ~9.3 KB 3-case batch. | ~64K–128K tokens; accommodates full batch + multi-step reasoning trace. |
| **Measured Speed** | **Run 1 (3 cases): `13.4 s`** (`1.9x` faster) \| **Run 3 (`APP_001`): `5.74 s`** | **Run 2 (3 cases): `25.39 s`** (`Thought for 10s`) \| **Run 4 (`APP_001`): `4.25 s`** (`Thought for 1s`) |
| **Cost** | Lower token cost without multi-step reasoning-token overhead. | Higher output token latency/cost when `DeepThink` runs extended chains. |
| **Privacy** | External cloud inference; safe only via Stage 1 scrubbing (needs ZDR API in prod). | Cloud UI requires Stage 1 scrubbing; open-weights R1 supports private VPC self-hosting. |
| **Integration** | Strict JSON; rated `APP_003` **`HIGH`** risk (2 mandate discrepancies). | Strict JSON; rated `APP_003` **`MEDIUM`** risk (weighted complete KYC). |

### Key Empirical Finding (`APP_003` Risk Drift) & Hybrid Choice
Even when both models detected the exact same `INR -300,000 (-17.65%)` loan variance and `+12 months` tenure variance on `APP_003`, ChatGPT assigned `HIGH` risk while DeepSeek-R1 assigned `MEDIUM` risk. That proved why PaySphere should use a **Hybrid Deterministic Python + Fast LLM Architecture**: Fast LLM for unstructured extraction (`1.9x` faster on batches at equal `100%` accuracy), **deterministic Python** for arithmetic math, objective `risk_rating`, and Gate 4 HITL locking, escalating only complex edge cases to Reasoning R1.

All 8 prompt and output screenshots are archived in [`evidence/screenshots/`](../evidence/screenshots) (`chatgpt_run1_prompt.png`, `chatgpt_run1_3cases.png`, `chatgpt_run3_prompt_and_output.png`, `chatgpt_run3_case01.png`, `deepseek_run2_prompt.png`, `deepseek_run2_3cases.png`, `deepseek_run4_prompt_and_output.png`, `deepseek_run4_case01.png`).

---

## Part 6 — Complete Results, Business Question & Responsible AI Verdict

### Answering the Business Question: *"Which onboarding checks fail most often?"*
From the 50-case `deterministic_python_fallback` run (`80.45 ms` total runtime, `32` clean / `18` defective, `26` individual check failures, `50/50` locked to `PENDING_OFFICER_SIGN_OFF`):

| Rank | Onboarding Check Category | Failed Packets | % of 50 Packets | Share of 26 Failures |
| :---: | :--- | :---: | :---: | :---: |
| **1** | **Annual Turnover Mismatch (Form vs. Bank Credits)** | **9** | **18.0%** | **34.6%** |
| **2** | **Missing Mandatory KYC / Form Field(s)** | **6** | **12.0%** | **23.1%** |
| **3** | **Loan Amount Mismatch (Form vs. Bank Mandate)** | **4** | **8.0%** | **15.4%** |
| **4** | **Loan Tenure Mismatch (Form vs. Bank Mandate)** | **3** | **6.0%** | **11.5%** |
| **5** | **Business Registration ID Mismatch (Form vs. Reg Doc)** | **2** | **4.0%** | **7.7%** |
| **6** | **GSTIN Mismatch (Form vs. GST Certificate)** | **2** | **4.0%** | **7.7%** |

### Separated Verification Channels, Productivity & Limitations
- **Three Strictly Separated Verification Channels (`APP_001` & Model Comparison):**
  1. **10-Run Deterministic Python Repeatability (`APP_001`):** `10/10` schema-valid fallback runs averaged `1.071 ms` (`1` unique SHA-256 hash `91925483212602450f742a2d25b8384a65a06688feee7c2cf6212edd60518cd8`).
  2. **4 Historical Manual Browser Experiments (`evidence/live_browser_runs.json`):** ChatGPT `Auto` (`13.4 s` on `APP_002–004`; `5.74 s` on `APP_001`) and DeepSeek-R1 `DeepThink` (`25.39 s` on `APP_002–004`; `4.25 s` on `APP_001`), archived with 8 screenshots.
  3. **10-Run Live Python LLM API Reliability & API Comparison:** Explicitly recorded as **`NOT_EXECUTED_API_UNAVAILABLE`** (`outputs/reliability_10_runs.csv`, `outputs/model_comparison.csv`) without `.env` API keys rather than fabricating API output.
- **Productivity Impact (500 Packets/Month):** Drops estimated manual review from `12–15 min/packet` (`100–125 hrs/month`, rubric `2.5/5`) to automated triage (`80.45 ms` across 50 packets in Python fallback) + officer verification at `~3 min/packet` (`~25 hrs/month`, rubric `4.8/5`) — a `~75–80%` estimated time saving.
- **Limitations:** **OCR is NOT implemented** (digital `.txt`/`.json` inputs only; scanned PDFs/images require Stage 0 OCR), regex PII masking needs statistical NER for free-form text, and live cloud LLM API testing remains unexecuted until `.env` credentials are configured.
- **Responsible AI Verdict:** **CONDITIONAL GO** for **Pilot Shadow Mode** (ZDR API / private VPC hosting, Stage 0 OCR, mandatory officer sign-off); **NO-GO** for autonomous AI credit approval or rejection.

---

## Part 7 — Live Viva Demo Script & Top 12 Examiner Q&A ([`src/viva_demo.py`](../src/viva_demo.py))

### Live Terminal Demo Walkthrough
During viva, [`src/viva_demo.py`](../src/viva_demo.py) runs all 4 stages live on any application (`APP_001`–`APP_050`) without altering saved outputs, using `apply_dynamic_tolerance()` to test custom INR tolerance `%` on the spot while keeping `loan_tenure`, `gstin_id`, and `registration_id` strictly `0`-tolerance and keeping `approval_status` locked at `PENDING_OFFICER_SIGN_OFF`:

```bash
cd PaySphere-KYC-Prompt-Engineering

# 1. Interactive examiner mode (enter APP ID and INR tolerance % live)
python3 src/viva_demo.py

# 2. Clean baseline case (APP_001 - Kaveri Foods)
python3 src/viva_demo.py --app APP_001 --tolerance 0

# 3. Tricky transposition + turnover mismatch (APP_004 - Malnad Mart: 1068 vs 1086)
python3 src/viva_demo.py --app APP_004 --tolerance 0

# 4. Dynamic tolerance demo (APP_003 - waives -17.65% loan variance at 20%, still flags +12m tenure!)
python3 src/viva_demo.py --app APP_003 --tolerance 20
```

### Top 12 Examiner Cross-Questions & Model Answers

1. **Q: Why did PaySphere need a 4-stage pipeline instead of one prompt?**  
   **A:** Chaining enforces separation of concerns: Stage 1 scrubs PII *before* inference (`validate_stage_1`), Stage 2 isolates `main_form` vs. `attachments` (`validate_stage_2`), Stage 3 performs deterministic 9-KYC & 5-pair variance checks (`validate_stage_3`), and Stage 4 enforces the HITL lock (`validate_stage_4`).

2. **Q: How does `verify_pii_gate()` guarantee no raw PII reaches external models?**  
   **A:** `scrub_pii()` in `src/pii_scrubber.py` replaces contact/director/signatory lines and matches `EMAIL_PATTERN`, `PHONE_PATTERN`, `PAN_PATTERN`, `AADHAAR_PATTERN`, `UPI_PATTERN`, raw bank accounts, and IFSC codes into `[REDACTED_*]`. `verify_pii_gate()` re-scans `sanitized_document_text` and raises `PIIGateError` if any residual pattern or missing section is detected.

3. **Q: What hallucination occurred in `v1.0` and how did you fix it?**  
   **A:** On `APP_018` (`Crescent Distributors`), `requested_tenure_months` is `[NOT PROVIDED]`. `v1.0` coerced it to `0`, inventing a false variance. In `v1.1`, adding an explicit negative constraint (*output `null` when absent*) eliminated the `Wrong` score (`18/30 → 19/30`), and `v1.2` labels that pair `UNVERIFIABLE_MISSING_DATA`.

4. **Q: Why separate `main_form` and `attachments` in Stage 2 JSON?**  
   **A:** Flat schemas force a single field like `annual_turnover` to overwrite or blend conflicting values between the Main Form (`INR 5,400,000`) and Bank Credits (`INR 4,210,000`). Separating namespaces preserves exact provenance for Stage 3 auditing.

5. **Q: Which PaySphere onboarding checks fail most often in your 50-case study?**  
   **A:** **Annual Turnover Mismatch (Form vs. Bank Credits)** fails most often (**9/50 = 18.0%**, or **34.6%** of all 26 failures), followed by **Missing Mandatory KYC / Form Fields** (**6/50 = 12.0%**, led by `kyc.cancelled_cheque` with 3 failures).

6. **Q: How did your solution catch subtle ID typos like `APP_004` (`1068` vs `1086`)?**  
   **A:** By enforcing strict case-sensitive string equality (`mf["declared_registration_id"] == reg["registration_id"]`) and explicitly forbidding LLMs from ignoring single-character or digit-transposition differences in `prompts/prompt_library.md`. Both ChatGPT and DeepSeek-R1 caught `1068` vs `1086` live.

7. **Q: What happened when you compared ChatGPT (`Auto`) and DeepSeek-R1 (`DeepThink`) on identical inputs?**  
   **A:** Both scored `100%` on cross-document mismatch detection across `APP_002`, `APP_003`, `APP_004`, and `APP_001`. ChatGPT was **1.9x faster** on the 3-case batch (`13.4 s` vs. `25.39 s` with `10s` DeepThink), while DeepSeek-R1 was faster on single clean `APP_001` (`4.25 s` vs. `5.74 s`).

8. **Q: Did ChatGPT and DeepSeek-R1 disagree on anything during live tests?**  
   **A:** Yes — on `APP_003` (2 mandate discrepancies + complete KYC), ChatGPT assigned `risk_rating: "HIGH"` whereas DeepSeek-R1 assigned `"MEDIUM"`. That proved subjective labels should be moved out of the LLM into deterministic Python (`issue_total == 0 -> LOW, 1 -> MEDIUM, 2+ -> HIGH`).

9. **Q: Why did you choose Human-in-the-Loop (HITL) instead of Human-on-the-Loop or Out-of-the-Loop?**  
   **A:** RBI Digital Lending guidelines require human accountability for credit underwriting, and clerical discrepancies (like a swapped digit in `APP_004` or a mismatched NACH mandate in `APP_003`) require merchant clarification rather than automated rejection.

10. **Q: How do you technically prevent the AI from auto-approving or auto-rejecting?**  
    **A:** `validate_stage_4()` requires `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited is True`, and scans the serialized JSON for `PROHIBITED_DECISION_STRINGS` (`AUTO_APPROVED`, `AUTO_REJECTED`, etc.), raising `ValidationGateError` if found.

11. **Q: In `src/viva_demo.py`, what happens if we raise INR tolerance to `20%` on `APP_003`?**  
    **A:** `apply_dynamic_tolerance()` updates `loan_amount` (`-17.65%`) to `MATCH_WITHIN_20%_TOLERANCE`, **but keeps `loan_tenure`, `gstin_id`, and `registration_id` at strict 0-tolerance**, so the `+12 months` tenure mismatch still flags (`MEDIUM` risk) and `approval_status` stays `PENDING_OFFICER_SIGN_OFF`.

12. **Q: What is missing before PaySphere deploys this to 500 real merchant packets/month?**  
    **A:** Two production upgrades: (1) adding a **Stage 0 OCR parser** before Stage 1 to convert scanned bank statement and GST PDFs into text, and (2) migrating from free web UIs to an enterprise **Zero-Data-Retention API** or **private VPC-hosted model**.
