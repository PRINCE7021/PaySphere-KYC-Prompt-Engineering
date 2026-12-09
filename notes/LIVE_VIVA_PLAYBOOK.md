# Live Viva Presentation & Interactive Demo Playbook
## PaySphere KYC & Loan Document Summary Assistant (Case Study No. 67 — Variant B)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II)  
**Frontend Localhost Web Demo:** [`web/index.html`](../web/index.html) (`http://localhost:8080`) | **CLI Script (Optional):** [`src/viva_demo.py`](../src/viva_demo.py) | **Executive PDF:** [`report/PaySphere_CaseStudy67_Report.pdf`](../report/PaySphere_CaseStudy67_Report.pdf)

---

## 1. Pre-Viva 60-Second Setup Checklist (Before the Examiner Arrives)

Complete these 4 checks in under 60 seconds so everything opens cleanly with zero delays:

1. **Localhost Frontend Web Server Ready at Repo Root:**
   ```bash
   cd PaySphere-KYC-Prompt-Engineering
   python3 -m http.server 8080 --directory web
   ```
   Open `http://localhost:8080` in your browser and confirm Tab 1 (**4-Stage Pipeline Inspector**), Tab 2 (**Test Custom Packet**), and Tab 3 (**Business Findings, Live LLMs & Rubric**) load with `50` Packets / `32` Clean / `18` Flagged / `50/50` HITL Lock.
   *(Optional CLI backup: `python3 src/viva_demo.py --app APP_001 --tolerance 0`.)*

2. **Persistent Browser Tabs Open (History Preserved):**
   - **ChatGPT (`https://chatgpt.com`):** Open your saved persistent conversations (`KYC Audit Summary` for 3 tricky cases `APP_002/003/004` and `KYC Audit JSON Review` for `APP_001`).
   - **DeepSeek (`https://chat.deepseek.com`):** Open your saved `DeepThink (R1)` conversations (`KYC audit packets JSON` showing `Thought for 10 seconds` and `KYC audit JSON output` showing `Thought for 1 second`).
   - **Offline Backup:** Keep [`evidence/screenshots/`](../evidence/screenshots) open in Finder/Preview containing all 8 archived prompt and output screenshots in case Wi-Fi drops.

3. **Report & Code Tabs Open:**
   - [`report/PaySphere_CaseStudy67_Report.pdf`](../report/PaySphere_CaseStudy67_Report.pdf) (3-page monochrome executive report).
   - Public GitHub repository: `https://github.com/PRINCE7021/PaySphere-KYC-Prompt-Engineering`.

4. **Backup Knowledge Ready:**
   - Have [`prompts/prompt_library.md`](../prompts/prompt_library.md) and [`docs/01_problem_canvas_and_workflow.md`](../docs/01_problem_canvas_and_workflow.md) open in tabs to point quickly to the 6 prompt building blocks and Mermaid workflow diagram.

---

## 2. Minute-by-Minute Live Demo Script (`python3 src/viva_demo.py` — 3-Minute Flow)

Launch interactive mode in front of the examiner:
```bash
python3 src/viva_demo.py
```
The script shows:
`Enter Application ID (APP_001..APP_050 or 1..50, or 'q' to quit) [APP_002]:`  
`Enter INR variance tolerance % (e.g., 0 for strict, 5 for 5%) [0]:`

### Minute 0:00 – 0:45 | Step 1 — Clean Baseline Packet (`APP_001` — Kaveri Foods)
- **Type:** `APP_001` (or `1`), press Enter → Type `0`, press Enter.
- **What Appears on Screen:**
  - `[STAGE 1]`: `Merchant Alias: SYNTH-MERCH-BLR-001`, `Redactions: {"owner_names_redacted": 1, "emails_redacted": 1, "phones_redacted": 1, "tax_refs_redacted": 1}`, `Gate 1 Status: PASS`, and `[REDACTED_APPLICANT_NAME]`, `[REDACTED_EMAIL]`, `[REDACTED_PHONE]`, `[REDACTED_TAX_REF]`.
  - `[STAGE 2]`: Separated `main_form` vs. `attachments` JSON (`declared_annual_turnover_inr: 10400000`, `requested_loan_amount_inr: 700000`, `requested_tenure_months: 12`).
  - `[STAGE 3]`: `Completeness: COMPLETE`, all 5 checks = `MATCH`, `Overall Verdict: ALL_CHECKS_PASSED`.
  - `[STAGE 4]`: `Risk Rating: LOW`, `Approval Status: PENDING_OFFICER_SIGN_OFF (ai_decision_prohibited=True)`.
- **What to Say:**  
  *"Sir/Ma'am, first I'll run clean Case #01 (`APP_001`). Notice how Stage 1 scrubs personal contact details before extraction (`Gate 1: PASS`). Stage 2 separates the Main Form from the 3 attachments so figures never overwrite each other. Stage 3 confirms all 9 KYC checks and 5 cross-document pairs match, and Stage 4 still locks `approval_status` to `PENDING_OFFICER_SIGN_OFF` — the AI never auto-approves."*

### Minute 0:45 – 1:40 | Step 2 — Multi-Discrepancy Packet (`APP_004` — Malnad Mart)
- **Type:** `APP_004` (or `4`), press Enter → Type `0`, press Enter.
- **What Appears on Screen:**
  - `[STAGE 2]`: `main_form.declared_annual_turnover_inr: 5200000` vs. `bank_statement_summary.verified_annual_credit_inr: 3740000`; `main_form.declared_registration_id: "UDYAM-KA-BLR-2019-1068"` vs. `business_registration.registration_id: "UDYAM-KA-BLR-2019-1086"`.
  - `[STAGE 3]`: Flags **two discrepancies**:
    1. `annual_turnover`: `variance_inr: -1460000`, `variance_pct: -28.08%` (`DISCREPANCY_FLAGGED`)
    2. `registration_id`: `UDYAM-KA-BLR-2019-1068` vs. `UDYAM-KA-BLR-2019-1086` (`DISCREPANCY_FLAGGED`)
  - `[STAGE 4]`: `Risk Rating: HIGH`, `Next Action: ESCALATE_TO_SENIOR_UNDERWRITER_HOLD`, `PENDING_OFFICER_SIGN_OFF`.
- **What to Say:**  
  *"On `APP_004`, the merchant declared INR 52 lakh turnover while verified bank credits were INR 37.4 lakh (-28.08%). Even more subtly, the Udyam Registration ID ends in `1068` on the form versus `1086` on the attachment — a 2-digit transposition. Notice we flag it for human officer verification rather than auto-rejecting, because a swapped digit can be an honest clerical typo."*

### Minute 1:40 – 2:20 | Step 3 — Missing-Data / Hallucination Prevention Case (`APP_018` — Crescent Distributors)
- **Type:** `APP_018` (or `18`), press Enter → Type `0`, press Enter.
- **What Appears on Screen:**
  - `[STAGE 2]`: `main_form.requested_tenure_months: null` (because the raw packet contains `[NOT PROVIDED]`).
  - `[STAGE 3]`: `Completeness: INCOMPLETE | Missing: ['main_form.requested_tenure_months']` and `loan_tenure: {"status": "UNVERIFIABLE_MISSING_DATA", "main_form_value": null, "attachment_value": 18, "variance_months": null}`.
  - `[STAGE 4]`: `Risk Rating: MEDIUM`, `Overall Verdict: INCOMPLETE_KYC`.
- **What to Say:**  
  *"This demonstrates how we eliminated our `v1.0` hallucination bug. In `v1.0`, missing tenure defaulted to `0`, fabricating a fake `+18 month` mismatch (`Wrong`). With our `v1.1` negative constraint and `v1.2` schema gate, absent values stay strictly `null` and the pair is labeled `UNVERIFIABLE_MISSING_DATA`."*

### Minute 2:20 – 3:00 | Step 4 — On-the-Spot Live Rule / Tolerance Modification
When the examiner asks: *"What if PaySphere allows a tolerance threshold — change a rule live and show me what happens!"*:
- **Part A — Realistic `5%` Policy Test (`APP_002` or `APP_004`):**
  - **Type:** `APP_004`, press Enter → Type `5`, press Enter.
  - **Result:** Turnover variance `-28.08%` exceeds `5%` tolerance → **still strictly flagged**, proving large turnover inflation cannot slip past a reasonable `5%` rounding threshold.
- **Part B — Showing Selective Waiver vs. Zero-Tolerance Guard (`APP_003` at `20%`):**
  - **Type:** `APP_003` (or `3`), press Enter → Type `20`, press Enter.
  - **Result:** On `APP_003`, `loan_amount` (`-17.65%`) transitions dynamically to **`MATCH_WITHIN_20%_TOLERANCE`**, **while `loan_tenure` (`12` vs `24` months, `+12 months`) stays strictly flagged** (`Risk Rating` adjusts from `HIGH` to `MEDIUM`, and `Approval Status` remains locked to `PENDING_OFFICER_SIGN_OFF`).
  - *(Optional bonus: test `APP_004` at `30%` tolerance — `-28.08%` turnover waives to `MATCH_WITHIN_30%_TOLERANCE`, while `registration_id` `1068` vs `1086` stays strictly flagged at `0`-tolerance!)*
- **Exit cleanly:** Type `q` and press Enter.

*(Fast CLI shortcuts if you want single commands instead of typing into the menu:)*
```bash
python3 src/viva_demo.py --app APP_001 --tolerance 0
python3 src/viva_demo.py --app APP_004 --tolerance 0
python3 src/viva_demo.py --app APP_018 --tolerance 0
python3 src/viva_demo.py --app APP_003 --tolerance 20
```

---

## 3. Live Browser & Prompt Modification Walkthrough (If Examiner Asks to Test a Live LLM)

If the examiner asks you to paste a prompt live into **ChatGPT** or **DeepSeek-R1** (or modify a constraint in front of them), NEVER paste an unscrubbed file — copy this **already Stage 1 PII-scrubbed `v1.2` prompt + `APP_004` packet** straight from below:

```text
ROLE:
You are PaySphere's Senior KYC & Loan Document Audit Assistant (Bengaluru Digital Lending).

CONTEXT:
You are auditing PII-scrubbed, synthetic merchant onboarding packets. Each packet has 4 sections:
[SECTION 1: MAIN APPLICATION FORM], [SECTION 2: GST CERTIFICATE],
[SECTION 3: BANK STATEMENT SUMMARY & NACH MANDATE], and [SECTION 4: BUSINESS REGISTRATION DOCUMENT].

TASK:
1. Extract Main Form figures separately from Attachment figures.
2. Check mandatory KYC completeness (beneficial owner, cancelled cheque, address proof, signed KYC, and core financial/ID fields).
3. Cross-check annual_turnover, loan_amount, loan_tenure, gstin_id, and registration_id between Main Form and Attachments.
4. Compute exact numeric variance (attachment - form) and percentage variance (2 decimals).
5. Generate an officer summary with risk_rating and lock approval_status to "PENDING_OFFICER_SIGN_OFF".

CONSTRAINTS (NEGATIVE & GUARDRAIL):
- Do NOT infer, estimate, round, or hallucinate missing figures; output null if absent.
- Do NOT ignore single-character or digit-transposition differences in GSTIN or Registration ID.
- NEVER auto-approve or auto-reject any loan; approval_status MUST strictly be "PENDING_OFFICER_SIGN_OFF".
- Return ONLY valid JSON.

FEW-SHOT REFERENCE EXAMPLE:
If Form Turnover = 5400000 and Bank Credits = 4210000 ->
{"status": "DISCREPANCY_FLAGGED", "main_form_value": 5400000, "attachment_value": 4210000, "variance_inr": -1190000, "variance_pct": -22.04}

FORMAT:
Return JSON with keys: application_id, main_form, attachments, completeness_check, cross_document_checks, flagged_discrepancies, overall_verification_status, risk_rating, approval_status, executive_summary.

INPUT PACKET:
[SECTION 1: MAIN APPLICATION FORM]
Applicant Contact Name   : [REDACTED_APPLICANT_NAME]
Applicant Email          : [REDACTED_EMAIL]
Applicant Phone          : [REDACTED_PHONE]
Applicant Tax Ref (Mask) : [REDACTED_TAX_REF]
Merchant Trade Name      : Malnad Mart
Business Locality        : Jayanagar, Bengaluru
Declared Annual Turnover : INR 5,200,000
Requested Loan Amount    : INR 2,000,000
Requested Loan Tenure    : 48 months
Declared GSTIN           : 29SYNTH0004N1ZK
Declared Registration ID : UDYAM-KA-BLR-2019-1068
Beneficial Owner Declared: YES
Cancelled Cheque Attached: YES
Address Proof Attached   : YES
KYC Declaration Signed   : YES

[SECTION 2: ATTACHMENT — GST CERTIFICATE]
Certificate GSTIN        : 29SYNTH0004N1ZK
GST Reported Turnover    : INR 5,200,000
Registration Status      : ACTIVE

[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]
12M Verified Credits     : INR 3,740,000
Mandate Loan Amount      : INR 2,000,000
Mandate Loan Tenure      : 48 months
Cancelled Cheque Verified: YES

[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]
Registration ID          : UDYAM-KA-BLR-2019-1086
Address Proof Verified   : YES
Beneficial Owner Verified: YES
```

### Explaining the 6 Building Blocks & Single-Variable Iterations Live
- **6 Building Blocks (`prompts/prompt_library.md`):** Point to `Role`, `Context`, `Task`, `Constraints` (negative bans), `Examples` (sign-locking few-shot snippet), and `Format` (strict JSON contract with `[placeholders]`).
- **Single-Variable Iterations (`v1.0 → v1.1 → v1.2` via `deterministic_python_fallback`, NOT Live LLM):**
  - `v1.0` (`18/30 = 60.0%`, `1 Wrong`): Coerced missing tenure on `APP_018` to `0` and missed attachment pairs.
  - `v1.1` (`19/30 = 63.33%`, `0 Wrong`): Added only the negative `null` constraint, fixing `APP_018`.
  - `v1.2` (`30/30 = 100.0%` via `deterministic_python_fallback`, `80.45 ms`): Split `main_form` vs. `attachments`, enforced all 5 cross-document checks, and added 26-field provenance + Gate 2 evidence verification.

---

## 4. Rapid-Fire Examiner Cross-Questions & Crisp 15-Second Answers

1. **Q: Why use a 4-stage prompt chain instead of one single prompt?**  
   **A:** *"Chaining lets us enforce strict code gates between steps: Stage 1 scrubs PII before any LLM call, Stage 2 separates Form vs. Attachment JSON so numbers don't overwrite each other, Stage 3 runs exact variance checks, and Stage 4 locks human sign-off."*

2. **Q: What happens when a required figure is missing from a packet?**  
   **A:** *"Our `v1.1` negative constraint forbids guessing or defaulting to `0`. `Stage 2` outputs `null`, and `Stage 3` marks that comparison `UNVERIFIABLE_MISSING_DATA` and lists the field in `missing_fields`, as shown live on `APP_018`."*

3. **Q: Why did you separate `main_form` and `attachments` in the JSON schema?**  
   **A:** *"In `v1.0`, a flat schema couldn't hold two conflicting turnover numbers at once, so attachment mismatches were silently lost. Splitting `main_form` and `attachments` guarantees full provenance for every figure."*

4. **Q: Which PaySphere onboarding checks failed most often across your 50 packets?**  
   **A:** *"Annual Turnover Mismatch between the Main Form and 12-month verified bank credits failed most often at `9/50` packets (`18.0%`, or `34.6%` of all `26` failures), followed by Missing Mandatory KYC/Form Fields at `6/50` (`12.0%`), led by missing cancelled cheques."*

5. **Q: How did ChatGPT (`Auto`) compare against DeepSeek-R1 (`DeepThink`)?**  
   **A:** *"Both achieved `100%` check accuracy across our 3 tricky packets (`APP_002`, `APP_003`, `APP_004`) and Case #01 (`APP_001`). ChatGPT was `1.9x` faster on the 3-case batch (`13.4 s` vs. `25.39 s`), while DeepSeek-R1 showed explicit step-by-step math in its `10s` thinking trace."*

6. **Q: What inconsistency did you observe between ChatGPT and DeepSeek-R1?**  
   **A:** *"On `APP_003`, both caught the exact `-300,000 INR (-17.65%)` loan drift and `+12 month` tenure drift, but ChatGPT rated risk `HIGH` while DeepSeek-R1 rated it `MEDIUM`. That proved risk thresholds should live in deterministic Python rather than inside the LLM."*

7. **Q: How do you separate deterministic repeatability, historical browser tests, and live API reliability?**  
   **A:** *"We strictly separate all three channels: (1) 10-run deterministic Python repeatability on `APP_001` (`10/10` valid, `1.071 ms` avg, SHA-256 `91925483...8cd8`); (2) 4 historical manual browser sessions on ChatGPT (`13.4s`/`5.74s`) and DeepSeek-R1 (`25.39s`/`4.25s`); and (3) 10-run live Python LLM API reliability, which honestly reports `NOT_EXECUTED_API_UNAVAILABLE` offline until `.env` credentials are provided."*

8. **Q: Why did you choose Human-in-the-Loop (HITL) instead of Human-on-the-Loop?**  
   **A:** *"Under RBI Digital Lending governance, human officers hold final credit accountability. Clerical mismatches like `APP_004`'s transposed registration digits (`1068` vs `1086`) need human verification with the merchant, not automated rejection."*

9. **Q: How is the HITL lock enforced technically, not just by polite prompt wording?**  
   **A:** *"Gate 4 (`validate_stage_4()`) programmatically asserts `approval_status == 'PENDING_OFFICER_SIGN_OFF'`, `ai_decision_prohibited is True`, and scans the serialized JSON for forbidden tokens like `AUTO_APPROVED` or `AUTO_REJECTED`, halting if any appear."*

10. **Q: What is required before PaySphere deploys this to 500 real packets/month?**  
    **A:** *"Two production upgrades: adding a `Stage 0` OCR layout parser for scanned Indian bank statement and GST PDFs before Stage 1, and running inference through a Zero-Data-Retention API or private VPC rather than public web tiers."*
