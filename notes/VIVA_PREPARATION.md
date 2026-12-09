# Complete Bilingual Viva Preparation Guide (Simple English + Hinglish)

**Project:** PaySphere — KYC & Loan Document Summary Assistant (Case Study No. 67, Variant B)  
**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  

> **How to Use This Guide:** Every core concept is explained twice — first in **clear, beginner-friendly English**, and right below in **natural Hinglish** — followed by a file-by-file map of the codebase and high-probability examiner Q&A.

---

## Part 1 — Core Project & AI Concepts (English + Hinglish)

### 1. What is PaySphere & What Problem Does This Project Solve?
- **Simple English:** PaySphere is a merchant onboarding and working-capital lender in Bengaluru receiving ~500 merchant loan packets every month. Before approving a loan, KYC and underwriting officers must manually read 4 different documents per merchant and verify that KYC fields are complete and numbers/IDs match across every document. Doing this manually takes ~12–15 minutes per packet and makes officers miss tiny errors like `1068` vs `1086`. Our assistant automates packet extraction, completeness checking, cross-document comparison, and executive brief generation while keeping final loan sign-off strictly with the human officer.
- **Hinglish:** PaySphere ek Bengaluru fintech company hai jo merchants ko working-capital loan deti hai (~500 applications per month). Loan dene se pehle officer ko har merchant ke 4 alag documents check karne padte hain. Haath se check karne mein 12–15 minute lagte hain aur `1068` vs `1086` jaisi chhoti galti miss ho jaati hai. Hamara AI assistant 4 documents ko read karke missing KYC, amount/tenure/ID mismatch aur ek clean summary officer ko bana kar deta hai — par final decision sirf human officer hi leta hai.

### 2. What Are the 4 Documents in Every Merchant Packet?
- **Simple English:**
  1. **Main Application Form (`SECTION 1`):** Merchant trade name, declared annual turnover, requested loan amount, tenure (months), declared GSTIN, registration ID, and 4 KYC checkboxes (beneficial owner, cancelled cheque, address proof, signed declaration).
  2. **GST Certificate (`SECTION 2`):** Official GSTIN, GST-reported annual turnover, and GST active status.
  3. **Bank Statement Summary & NACH Mandate (`SECTION 3`):** Verified 12-month bank credits (actual incoming cashflow), cancelled cheque verification, NACH auto-debit mandate loan amount, and mandate tenure.
  4. **Business Registration Document (`SECTION 4`):** Official UDYAM/ROC registration ID, entity type, registered city, address proof check, and beneficial owner check.
- **Hinglish:** Har merchant application mein 4 parts hote hain: (1) Main Form jisme merchant khud apna turnover, loan amount, tenure, GSTIN aur KYC details bharta hai; (2) GST Certificate jisme government-registered GSTIN aur turnover hota hai; (3) Bank Statement aur NACH Mandate jisme asli bank credits aur auto-debit EMI ka amount/tenure hota hai; (4) Business Registration Document jisme UDYAM/ROC ID aur address/owner verification hota hai.

### 3. What is Prompt Engineering & the 6 Building Blocks?
- **Simple English:** Prompt Engineering means designing exact instructions, structure, and guardrails so an LLM outputs accurate, predictable data instead of guessing. Every major prompt in `prompts/prompt_library.md` follows 6 building blocks:
  1. **Role:** Who the AI acts as (e.g., *KYC Intake Extractor*, *Financial Auditor*).
  2. **Task / Objective:** Exact job to perform (e.g., *Extract structured JSON only*).
  3. **Context / Domain Rules:** Bengaluru fintech domain, PaySphere rules, sanitized merchant text.
  4. **Constraints & Negative Rules:** Do NOT invent values, preserve missing values as `null`, NEVER issue loan approvals/rejections.
  5. **Output Format:** Exact strict JSON keys and enum labels.
  6. **Tone / Style:** Factual, neutral, audit-ready underwriter language.
- **Hinglish:** Prompt Engineering ka matlab hai AI ko itna clear instruction dena ki woh andaza na lagaye aur har baar exact format mein sahi jawab de. Iske 6 pillars hote hain: **Role** (AI kaun hai), **Task** (kya kaam karna hai), **Context** (PaySphere KYC rules aur input data), **Constraints** (kya bilkul nahi karna hai — jaise missing value ko `0` mat banao ya loan approve mat karo), **Output Format** (strict JSON keys), aur **Tone** (neutral audit style).

### 4. What is Prompt Chaining & Why Not Use One Huge Prompt?
- **Simple English:** Instead of asking one giant prompt to hide PII, parse text, check math, and write a summary all at once, **Prompt Chaining** splits work into 4 focused stages (`Stage 1 -> Stage 2 -> Stage 3 -> Stage 4`) with Python validation gates between every stage:
  - **Stage 1 (`src/pii_scrubber.py`):** Mask personal PII in Python BEFORE AI sees it -> Gate 1 check.
  - **Stage 2 (`src/fact_extraction.py`):** Extract separated `main_form` and `attachments` facts + provenance -> Gate 2 check.
  - **Stage 3 (`src/validation.py`):** Check KYC completeness + 5 cross-document pairs -> Gate 3 check.
  - **Stage 4 (`src/pipeline.py`):** Compute risk & executive officer brief with mandatory `PENDING_OFFICER_SIGN_OFF` lock -> Gate 4 check.
- **Hinglish:** Ek bade mega-prompt mein AI galti kar sakta hai aur math weak ho jaati hai. Isliye humne **Prompt Chaining** use ki — kaam ko 4 chhote steps mein toda. Har step ke beech ek Python security/validation gate hai: pehle PII chhupao (Gate 1), fir JSON nikalo (Gate 2), fir Python se exact math aur ID match check karo (Gate 3), aur last mein Human Sign-Off lock ke saath summary banao (Gate 4).

### 5. What is JSON & Why Did `v1.0` -> `v1.1` -> `v1.2` Improve Accuracy?
- **Simple English:** JSON is structured key-value data that Python code can validate cleanly.
  - **`v1.0` (`60.0%`, 18/30):** Had a flat schema and turned `[NOT PROVIDED]` missing fields into `0` (`APP_018` became `Wrong` because `0` months looked like an 18-month mismatch!).
  - **`v1.1` (`63.33%`, 19/30):** Added negative constraint *"keep missing fields as `null`, never `0`"* -> fixed `APP_018` (`Wrong` -> `Correct`), leaving 11 `Partly Correct` because attachment numbers were not compared separately.
  - **`v1.2` (`100.0%`, 30/30 evaluated via `deterministic_python_fallback` — NOT a live LLM):** Split JSON into `main_form` vs `attachments` namespaces, required 26-field provenance (`source_document`, `source_evidence`, `extraction_status`, `confidence`) checked by Gate 2 (`validate_stage_2`), and added Stage 3's 5 cross-document checks -> caught every turnover variance, mandate drift, and trailing ID transposition (`1068` vs `1086`). If an LLM response omits provenance or cites ungrounded evidence, Stage 2 fails strict validation (`ValidationGateError`) or downgrades the unsupported field to `UNVERIFIABLE` / `null`.
- **Hinglish:** JSON key-value format hota hai jisse Python easily numbers aur IDs check kar sakta hai. `v1.0` mein galti yeh thi ki `[NOT PROVIDED]` ko AI `0` maan leta tha (`APP_018` wrong ho gaya). `v1.1` mein humne negative rule lagaya ki missing value ko `null` rakho (`0` nahi), toh accuracy 60% se 63.33% hui. `v1.2` mein humne `main_form` aur `attachments` ko alag kiya aur Stage 3 cross-checks add kiye — tab sabhi 30 ground-truth cases 100% sahi pakde gaye.

### 6. How Does Python PII Scrubbing (`Regex`) Work & What Are Its Limits?
- **Simple English:** Before sending any merchant packet to a cloud LLM, `src/pii_scrubber.py` uses Python Regular Expressions (`regex`) to replace applicant names, emails, Indian mobile numbers, PAN/Aadhaar patterns, UPI handles (`...@upi`), unmasked 9–18 digit bank accounts, and IFSC codes with tags like `[REDACTED_EMAIL]`. Merchant business fields like trade name and GSTIN are preserved because we need them for verification. **Honest Limitation:** Regex works cleanly on structured labels and formatted IDs, NOT on arbitrary human names buried inside free-text sentences — real production needs statistical NER.
- **Hinglish:** Cloud LLM ko personal data bhejna unsafe hai. Isliye `src/pii_scrubber.py` Python regex use karke naam, email, phone, PAN, Aadhaar, UPI ID, raw bank account number aur IFSC ko `[REDACTED_...]` tag se replace kar deta hai, par merchant trade name aur GSTIN rehne deta hai taaki verification ho sake. Limitation yeh hai ki regex sirf structured format aur labels pakad sakta hai; agar kisi paragraph ke beech mein aam naam likha ho toh production mein NER model bhi chahiye hoga.

### 7. What Are Completeness Checking, Cross-Doc Consistency & Variance Tolerance?
- **Simple English:**
  - **Completeness Checking:** Ensures all required KYC items (`cancelled_cheque`, `address_proof`, `beneficial_owner_declaration`, `kyc_declaration`) and mandatory form numbers exist (`MISSING_MANDATORY_FIELD` if missing).
  - **Cross-Document Consistency (5 Checks):** Compares `annual_turnover` (Form vs Bank Credits), `loan_amount` (Form vs NACH), `loan_tenure` (Form vs NACH), `gstin_id` (Form vs GST Cert), and `registration_id` (Form vs Business Reg).
  - **Dynamic Tolerance (`--tolerance` in `viva_demo.py`):** Financial INR checks (`annual_turnover`, `loan_amount`) accept business-configurable variance `%` tolerance, whereas legal IDs (`GSTIN`, `Reg ID`) and `loan_tenure` stay at **strict `0%` tolerance** always.
- **Hinglish:** **Completeness** check karta hai ki saare KYC documents attached hain ya kuch missing hai. **Consistency** 5 cheezein cross-check karta hai: turnover, loan amount, tenure, GSTIN aur registration ID. `--tolerance` slider sirf INR amount aur turnover par lagta hai; tenure aur GSTIN/Registration ID par hamesha **strict 0% tolerance** rehta hai kyunki ek digit ki galti bhi (`1068` vs `1086`) fraud ya typo ho sakta hai.

### 8. Repeatability vs. Live LLM Reliability & Model Comparison (`Fast` vs `Reasoning`)
- **Simple English:**
  - **10-Run Deterministic Python Repeatability:** Running our Python `deterministic_python_fallback` 10 times on `APP_001` produces the exact same SHA-256 hash (`91925483...8cd8`) in ~`1.071 ms` average (`80.45 ms` across all 50 packets). That measures **code consistency**, NOT live LLM reliability!
  - **10-Run Live Python LLM API Reliability & API Comparison:** Calls OpenAI-compatible APIs dynamically if `.env` has `LLM_API_KEY` and `REASONING_API_KEY`. Because no API keys exist in `.env` right now, our code honestly reports `NOT_EXECUTED_API_UNAVAILABLE` rather than faking results.
  - **10-Run Live ChatGPT Reliability (`outputs/browser_reliability_10_runs.csv`):** 10 separate fresh persistent ChatGPT chats on `APP_001` (`11.64s` avg) produced `10/10` valid JSON and identical `ALL_CHECKS_PASSED` / `LOW` / `PENDING_OFFICER_SIGN_OFF`.
  - **30-Case Live DeepSeek-R1 Audit (`outputs/scored_30_cases_live_browser.csv`):** Evaluated all `APP_001`–`APP_030` live via `DeepThink ON` (Run 4, Run 2, and Batches 1–5), achieving `30/30` (`100%`) exact extraction, `null` preservation (`APP_018`), and verification verdict accuracy, with `5/30` subjective `risk_rating` divergences (`APP_003`: ChatGPT=`HIGH`, DeepSeek=`MEDIUM`; `APP_007`/`011`/`015`/`022`: DeepSeek=`HIGH`, Python=`MEDIUM`) — proving why Stage 3 & Stage 4 risk rules must live in deterministic Python, not inside the LLM!
- **Hinglish:** Python code ko 10 baar chalane par same SHA-256 hash aana **10-Run Deterministic Repeatability** hai — isse AI ki live API reliability nahi maan sakte! Live Python API reliability aur API model comparison ke liye `.env` mein API key chahiye; kyunki abhi key set nahi hai, hamara code jhooth nahi bolta aur clearly `NOT_EXECUTED_API_UNAVAILABLE` print karta hai. Iske alawa humne web UI mein **10 fresh ChatGPT runs (`APP_001`, 11.64s avg)** aur **poore 30 cases DeepSeek-R1 (`APP_001`–`APP_030`, 100% extraction/verdict accuracy)** bhi live execute kiye! Live DeepSeek tests mein `5/30` cases par LLM ne risk rating (`MEDIUM` vs `HIGH`) thoda alag diya — isi liye risk rating aur final decision lock Python mein fix kiya gaya hai.

### 9. Human-in-the-Loop (`HITL`), Responsible AI & Explicit OCR Boundary
- **Simple English:** Every single output packet is permanently locked at `approval_status = "PENDING_OFFICER_SIGN_OFF"` with `ai_decision_prohibited = true`. Gate 4 raises `ValidationGateError` if any note attempts to say `"APPROVED"` or `"REJECTED_BY_AI"`. And **OCR is NOT implemented**: this pipeline processes text/JSON packets cleanly, so scanned PDFs or photos require an upstream OCR parser in production.
- **Hinglish:** AI kabhi khud loan pass ya fail nahi kar sakta — har output par `PENDING_OFFICER_SIGN_OFF` lock laga hai aur Gate 4 automatic approval words block kar deta hai. Saath hi yeh yaad rakhna zaroori hai ki is project mein **OCR implemented nahi hai** — yeh system digital `.txt`/`.json` documents par chalta hai; scanned image PDF ke liye aage Stage 0 OCR lagana padega.

---

## Part 2 — Complete Codebase Map (Every File & Role)

| File | What to Say in Viva (One-Liner) | Key Functions to Mention |
| :--- | :--- | :--- |
| [`src/pii_scrubber.py`](../src/pii_scrubber.py) | Stage 1 privacy boundary; scrubs names, phones, emails, PAN, Aadhaar, UPI, bank acct, IFSC + Gate 1 check | `scrub_pii()`, `verify_pii_gate()`, `PIIGateError` |
| [`prompts/prompt_library.md`](../prompts/prompt_library.md) | Holds versioned prompt templates (`v1.0`/`v1.1`/`v1.2`), 9 components, and Section 6 paired Sample Inputs & Outputs (`APP_001`/`002`/`004`/`018`) | `CHAIN_STAGE_2_EXTRACT`, `CHAIN_STAGE_3A/3B`, `CHAIN_STAGE_4_OFFICER_SUMMARY` |
| [`src/llm_client.py`](../src/llm_client.py) | Loads `.env`, parses `prompt_library.md`, calls OpenAI-compatible chat JSON endpoint with retry, returns `API_UNAVAILABLE` cleanly | `PromptLibraryLoader`, `LLMClient.complete_json()`, `load_env_file()` |
| [`src/fact_extraction.py`](../src/fact_extraction.py) | Stage 2 extractor (`auto`, `llm`, `deterministic`); outputs `main_form` & `attachments` + 26-field provenance validated against sanitized input | `extract_facts()`, `extract_deterministic()`, `_validate_and_ground_llm_evidence()` |
| [`src/validation.py`](../src/validation.py) | Gates 2, 3, 4; strict Stage 2 schema & provenance enforcement, `.strip().upper()` ID check, INR tolerance, HITL lock | `validate_stage_2()`, `run_completeness_and_consistency()`, `validate_stage_4()` |
| [`src/pipeline.py`](../src/pipeline.py) | End-to-end orchestrator running Stages 1–4 across all 50 packets and saving JSON, CSVs, and officer briefs | `process_single_application()`, `run_batch()` |
| [`src/model_comparison.py`](../src/model_comparison.py) | Compares `fast` vs `reasoning` API roles (or logs `NOT_EXECUTED_API_UNAVAILABLE`) + reads historical browser logs | `run_comparison()` |
| [`src/evaluate_benchmark.py`](../src/evaluate_benchmark.py) | Scores `v1.0`->`v1.2` across 30 ground-truth cases, measures 10-run Python repeatability & 10-run LLM API reliability | `evaluate_all()`, `run_llm_10_run_reliability()` |
| [`web/index.html`](../web/index.html) (`http://localhost:8080`) | Pure-frontend localhost web workbench showing all 50 packets, live INR tolerance slider, `v1.0` null-bug toggle, Gate 4 HITL simulator, & custom packet engine | Tabs 1–3 (`web/app.js`, `src/build_web_bundle.py`) |
| [`src/viva_demo.py`](../src/viva_demo.py) | Optional CLI demo inspecting Stages 1–4 on any case (`APP_001`–`APP_050`) with live tolerance & mode toggles | `run_demo_case()`, `apply_dynamic_tolerance()` |
| [`tests/`](../tests/) | 26 automated `unittest` tests checking PII leakage, PromptLoader, grounded mocked LLM, provenance rejection, cross-field evidence checks, malformed API envelopes, invalid Stage 2 rejection, Gate 4 lock, benchmark CSVs, browser `30/30` & `10/10` archives, and `web/` bundle assets | `python3 -m unittest discover -s tests -v` |

---

## Part 3 — Top Examiner Questions & Crisp Model Answers

1. **Q: Why did you design a 4-stage pipeline instead of sending the raw packet straight to ChatGPT/OpenAI in one prompt?**  
   - **English:** One prompt leaks PII externally, struggles with exact INR percentage arithmetic and trailing-digit transpositions (`1068` vs `1086`), and risks outputting unverified approval language. Splitting into Stage 1–4 lets Python guard privacy and math while prompts handle structured extraction and summaries.  
   - **Hinglish:** Ek single prompt mein PII leak hota hai, AI exact percentage calculation mein galti kar sakta hai, aur `1068` vs `1086` miss ho sakta hai. 4 stages se Python privacy, math aur HITL lock handle karta hai aur prompt semantic extraction/summary karta hai.

2. **Q: Wait — if no API key is in `.env`, is your pipeline fake or does it work offline?**  
   - **English:** Neither is hidden: under `--mode auto`, `src/llm_client.py` checks `.env`, explicitly logs `API_UNAVAILABLE`, and falls back transparently to `deterministic_python_fallback`, recording `extraction_method` in every JSON output. Under `--mode llm`, it raises `LLMUnavailableError`. Whenever valid keys are placed in `.env`, `extract_facts()` invokes `LLMClient.complete_json()` using the real rendered templates from `prompts/prompt_library.md`.  
   - **Hinglish:** Yeh bilkul transparent hai: `--mode auto` mein `.env` key na hone par system warning log karke `deterministic_python_fallback` use karta hai aur JSON mein clearly `extraction_method` likhta hai. `--mode llm` mein woh fail ho jaata hai error ke saath. Jaise hi `.env` mein key daaloge, real `LLMClient` live API call karega.

3. **Q: How did you verify `prompt_library.md` isn't just dead documentation?**  
   - **English:** `PromptLibraryLoader` in `src/llm_client.py` directly parses `<!-- PROMPT_ID: ... | VERSION: ... -->` blocks from `prompts/prompt_library.md` and injects `{SCRUBBED_PACKET_TEXT}` at runtime. `tests/test_extraction.py` verifies loading and mocked API extraction across `v1.0`, `v1.1`, and `v1.2`.  
   - **Hinglish:** `src/llm_client.py` mein `PromptLibraryLoader` runtime par `prompts/prompt_library.md` se exact tagged prompt load karta hai — aur `tests/test_extraction.py` mein iska automated test pass hota hai.

4. **Q: Which onboarding check fails most often in your 50-merchant study?**  
   - **English:** **Annual Turnover Mismatch** between the Main Application Form and 12-Month Verified Bank Credits is #1 (`9 / 50 = 18.0%`), followed by **Missing Mandatory KYC / Form Fields** (`6 / 50 = 12.0%`, led by missing cancelled cheques).  
   - **Hinglish:** Sabse zyada **Annual Turnover Mismatch** fail hota hai (`9/50 = 18%`), jahan merchant Form mein turnover zyada batata hai par bank credits kam hote hain. Doosre number par **Missing KYC/Form fields** (`6/50 = 12%`) hain.

5. **Q: Why can't the tolerance slider in `viva_demo.py` relax `GSTIN`, `Registration ID`, or `Tenure`?**  
   - **English:** Financial turnover/loan variations could have minor business-rounding tolerances, whereas an altered digit in GSTIN/Registration ID (`1068` vs `1086`) or a wrong loan tenure month count changes the legal contract identity (`0%` strict tolerance enforced in `src/validation.py`).  
   - **Hinglish:** Paiso mein chhoti rounding chhoot sakti hai agar bank rule allow kare, par Registration ID (`1068` vs `1086`), GSTIN ya tenure months badalna legal contract aur identity badal deta hai — isliye in par strict `0%` check lagaya hai.

6. **Q: Can your tool accept scanned PDF bank statements?**  
   - **English:** Not currently — **OCR is NOT implemented**. It accepts machine-readable text/JSON packets only. Adding an upstream Stage 0 OCR layout parser is our documented next engineering milestone.  
   - **Hinglish:** Abhi nahi — is version mein **OCR implemented nahi hai**. Yeh digital `.txt`/`.json` par chalta hai; scanned image PDF ke liye aage Stage 0 OCR lagana hoga.

---

## Part 4 — Live Demo Commands (Localhost Web App & Optional CLI Verification)

```bash
# 1. Start the pure-frontend localhost web workbench (http://localhost:8080)
python3 -m http.server 8080 --directory web

# 2. Run all 26 automated unit & integration tests
python3 -m unittest discover -s tests -v

# 3. Optional CLI pipeline & tolerance verification
python3 src/pipeline.py --mode auto --prompt-version v1.2
python3 src/viva_demo.py --app APP_002 --tolerance 0
python3 src/viva_demo.py --app APP_004 --tolerance 30
```
