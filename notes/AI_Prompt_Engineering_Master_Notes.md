# AI & Prompt Engineering Master Study Notes (Anchored to PaySphere Case Study No. 67 — Variant B)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University  
**Course:** B.Tech CSE (2025–29) — AI and Prompt Engineering (Semester II)  
**Reference Implementation:** [`prompts/prompt_library.md`](../prompts/prompt_library.md), [`src/pipeline.py`](../src/pipeline.py), [`src/viva_demo.py`](../src/viva_demo.py)

---

## 1. Foundations of LLM Behavior & Prompt Design

### Why Prompts Alone Fail Without Engineering Structure
Large Language Models (LLMs) are probabilistic next-token predictors. Without strict structural boundaries:
- **Schema Drift:** Output keys fluctuate (`turnover` vs `annual_turnover` vs `declared_annual_turnover_inr`).
- **Missing-Data Coercion (Hallucination):** Models treat `[NOT PROVIDED]` or blank fields as `0` or borrow numbers from another document section.
- **Silent Arithmetic & Transposition Blindness:** Models glance over 1–2 digit swaps (e.g., `UDYAM-KA-BLR-2019-1068` vs `1086`) unless explicitly instructed to perform character-exact comparison.
- **Policy Drift:** Subjective labels like `risk_rating` (`HIGH` vs `MEDIUM`) vary across model families when thresholds are left implicit.

### Core Terms Quick Reference
| Concept | Definition | PaySphere Case Study Example |
| :--- | :--- | :--- |
| **Context Window** | Maximum tokens (prompt + history + output) a model can attend to in one pass. | Batching 3 multi-section packets (`~9.3 KB` text in Run 1 & Run 2) fits cleanly within ChatGPT (`~32K–128K`) and DeepSeek-R1 (`~64K–128K`). |
| **Determinism & Repeatability** | Separating deterministic code repeatability from live LLM reliability & browser sessions. | (1) **10-run deterministic Python repeatability (`APP_001`):** `10/10` valid (`SHA-256 91925483...8cd8`, `1.071 ms` avg); (2) **4 historical manual browser experiments:** ChatGPT + DeepSeek-R1 (`Runs 1–4`); (3) **10-run live Python LLM API reliability:** `NOT_EXECUTED_API_UNAVAILABLE` without `.env` keys. |
| **PII Boundary** | Pre-inference redaction preventing sensitive personal records from reaching cloud LLMs. | Stage 1 ([`src/pii_scrubber.py`](../src/pii_scrubber.py): `scrub_pii` / `verify_pii_gate`) replaces names, emails, phones, PAN/Aadhaar, UPI, bank acct & IFSC with `[REDACTED_*]` before Stage 2. |

---

## 2. The Six Prompt Building Blocks (with Reusable Placeholders)

Every production prompt in [`prompts/prompt_library.md`](../prompts/prompt_library.md) follows the **6-Block Architecture** parameterized with `[PLACEHOLDERS]`:

1. **Role:** Anchors domain vocabulary and compliance posture (*"You are PaySphere's Senior KYC & Loan Document Audit Assistant"*).
2. **Context:** Supplies operational scale, regulatory context, and packet anatomy (`MAIN_APPLICATION_FORM`, `GST_CERTIFICATE`, `BANK_STATEMENT_SUMMARY`, `BUSINESS_REGISTRATION_DOCUMENT`) for `[APPLICATION_ID]`.
3. **Task:** Breaks work into numbered sequential actions (extract `main_form` vs `attachments` -> check 9 KYC items -> evaluate 5 cross-document pairs -> compute variances -> write brief).
4. **Constraints (Positive & Negative):** Enforces strict output boundaries (`Return ONLY valid JSON`) and negative bans (*"Do NOT infer, estimate, round, or default missing figures to `0`; output `null` verbatim"*).
5. **Examples (Few-Shot Anchors):** Shows the exact variance formula and sign convention (`attachment - form`, e.g., `-1190000`, `-22.04%`) so the model never flips sign direction (`form - attachment`).
6. **Format:** Defines the exact JSON schema and placeholder slot `[SANITIZED_DOCUMENT_TEXT]`, ensuring downstream parsers (`json.loads`) never fail.

---

## 3. Zero-Shot vs. Few-Shot vs. Chain-of-Thought Prompting

| Technique | Mechanism | Strengths | Weaknesses | PaySphere Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Zero-Shot** | Task description only; zero input/output examples. | Shortest token footprint; quick prototyping. | High risk of inverted variance signs (`+22.04%` vs `-22.04%`) or `0` on missing fields. | Used only in rejected `v1.0` baseline (`60.0%` 30-case accuracy). |
| **One-Shot / Few-Shot** | Includes 1+ canonical input-to-JSON transformation examples. | Locks exact field types, sign convention (`attachment - form`), and decimal rounding (`2` places). | Slightly longer system prompt. | **Adopted in `v1.2`** — yielded `100%` JSON schema match in Live Runs 1–4. |
| **Reasoning / Chain-of-Thought (DeepThink R1)** | Model generates internal step-by-step verification steps before final JSON. | Explicitly checks arithmetic (`(-1190000/5400000)*100 = -22.037037 -> -22.04`, seen in `deepseek_run2_prompt.png`). | ~1.9x slower on multi-case batches (`25.39s` vs `13.4s`). | Ideal for **ambiguous escalation review**, not bulk first-pass triage. |

---

## 4. Prompt Chaining & JSON Interface Contracts

Instead of asking a single giant prompt to scrub PII, extract figures, compute math, and write an officer email all at once, **Prompt Chaining** decomposes the workflow into 4 small, testable stages connected by strict **JSON Interface Contracts**:

```text
Raw Text ──▶ [Stage 1: PII Scrub] ──▶ Gate 1 (Zero raw email/phone/PAN regex)
                                        │
                                        ▼
         [Stage 2: Separated JSON] ◀── Sanitized 4-Section Text
                   │
                   ▼ Gate 2 (Numeric/null typing; separate main_form vs attachments)
         [Stage 3: 5 Cross-Checks] ──▶ Gate 3 (All 5 statuses & exact variances populated)
                   │
                   ▼
         [Stage 4: Officer Brief]  ──▶ Gate 4 (approval_status == "PENDING_OFFICER_SIGN_OFF")
```

### Key Architectural Insight: Why Separate `main_form` and `attachments`?
In `v1.0`, a flat JSON schema (`{"annual_turnover": ...}`) forced the model to pick a single turnover number when the Main Form declared `INR 5,400,000` and Bank Credits showed `INR 4,210,000`. Separating namespaces in `v1.2` (`main_form.declared_annual_turnover_inr` vs `attachments.bank_statement_summary.verified_annual_credit_inr`) eliminates source conflation and preserves an exact audit trail.

---

## 5. Negative Constraints, Hallucinations & Single-Variable Iteration

Changing **one variable per prompt iteration** isolates cause and effect:

- **`v1.0` (Baseline):** Flat schema, no negative constraints -> Coerced `[NOT PROVIDED]` tenure on `APP_018` (`Crescent Distributors`) to `0`, fabricating a false `+18 month` discrepancy (`18/30 = 60.0%`, `1 Wrong`).
- **`v1.1` (Single-Variable Change #1 — Added Negative Constraint):** Added *"Do not infer, estimate, or default missing figures to `0`; output `null`."* -> Eliminated the `Wrong` score (`19/30 = 63.33%`, `0 Wrong`), accurately preserving `APP_018` tenure as `null` (`UNVERIFIABLE_MISSING_DATA`).
- **`v1.2` (Single-Variable Change #2 — Namespace Split + 5 Cross-Checks + 26-Field Provenance):** Added separated `main_form` vs `attachments` schema, strict provenance grounding (`source_document`, `source_evidence`, `extraction_status`, `confidence`), and variance checks -> Closed all 11 missed attachment mismatches in offline `deterministic_python_fallback` evaluation (**`30/30 = 100.0%` via `deterministic_python_fallback`, NOT a live LLM**).

---

## 6. Deterministic Validation Gates & Hybrid AI Design

Prompt engineering alone is **probabilistic**; production fintech systems pair LLM prompts with **deterministic code gates**:

1. **Gate 1 (`verify_pii_gate` in `src/pii_scrubber.py`):** Fails fast with `PIIGateError` if any email, phone, PAN, Aadhaar, or UPI regex matches or missing document sections appear in sanitized text.
2. **Gate 2 (`validate_stage_2` + `_validate_and_ground_llm_evidence`):** Rejects incomplete schemas or missing provenance keys (`ValidationGateError`), verifies `source_evidence` against `sanitized_document_text` (downgrading unsupported values to `UNVERIFIABLE` / `null`), and enforces numeric/boolean/null typing before Stage 3.
3. **Gate 3 (`validate_stage_3`):** Ensures all 5 cross-document checks (`annual_turnover`, `loan_amount`, `loan_tenure`, `gstin_id`, `registration_id`) were explicitly evaluated.
4. **Gate 4 (`validate_stage_4`):** Hard guardrail requiring `approval_status == "PENDING_OFFICER_SIGN_OFF"`, `ai_decision_prohibited == True`, and zero forbidden tokens (`AUTO_APPROVED`, `AUTO_REJECTED`, `LOAN_APPROVED`).

### Why Hybrid Beats Pure-LLM Arithmetic & Risk Scoring
During live browser testing on `APP_003` (`Deccan Supply Co`, 2 mandate discrepancies + complete KYC):
- **ChatGPT `Auto`** output `"risk_rating": "HIGH"`.
- **DeepSeek-R1** output `"risk_rating": "MEDIUM"` (because KYC completeness weighed in its reasoning).
Both JSONs were structurally valid and caught the exact `-300,000 INR (-17.65%)` and `+12 months` variances, proving that **LLMs excel at extraction and summarization, whereas deterministic Python should enforce risk thresholds (`0 -> LOW`, `1 -> MEDIUM`, `2+ -> HIGH`) and variance math**.

---

## 7. Fast vs. Reasoning Model Trade-Offs (Live Evidence)

| Dimension | Fast Model (`ChatGPT Auto`) | Reasoning Model (`DeepSeek-R1 DeepThink`) |
| :--- | :--- | :--- |
| **3-Case Batch Latency** | **`13.4 s`** (1.9x faster) | **`25.39 s`** (includes `10s` thinking trace) |
| **Single-Case Latency (`APP_001`)** | **`5.74 s`** | **`4.25 s`** (brief `1s` thinking trace) |
| **Accuracy on `v1.2` Prompt** | `100%` (15/15 cross-checks + missing KYC) | `100%` (15/15 cross-checks + missing KYC) |
| **Best Fit in PaySphere** | High-volume first-pass extraction & summary across 500 packets/month. | Complex escalations requiring transparent step-by-step audit reasoning (or self-hosted open-weights VPC deployment). |

---

## 8. Responsible AI & Human-in-the-Loop (HITL) Governance

- **Human-in-the-Loop (HITL) vs. Human-on-the-Loop:**
  - *Out-of-the-Loop* (AI auto-decides) and *On-the-Loop* (AI approves unless a human stops it) violate RBI Digital Lending accountability and risk wrongly rejecting merchants over clerical typos (`1068` vs `1086` in `APP_004`).
  - **Human-in-the-Loop (Mandatory):** AI prepares structured evidence and highlights discrepancies, while a human credit officer performs final merchant clarification and sign-off (`50/50` locked in `outputs/validation_metrics.json`).
- **Bias & Fairness:** Objective arithmetic tolerances (testable live in [`src/viva_demo.py`](../src/viva_demo.py)) ensure Bengaluru merchants across all 12 localities and 8 categories are evaluated identically.
- **Privacy & Secrets Hygiene:** Zero real customer PII, passwords, or API keys exist anywhere; `Stage 1` strips identifiers prior to external inference.

---

## 9. Live Viva Rapid-Fire Q&A Prep

1. **Q: Which PaySphere onboarding checks fail most often in your 50-case study?**  
   **A:** **Annual Turnover Mismatch** (Form vs 12M verified bank credits) failed most often at **9/50 (`18.0%`)**, followed by **Missing Mandatory KYC / Form Fields** at **6/50 (`12.0%`)**, **Loan Amount Mismatch** (**4/50, `8.0%`**), **Loan Tenure Mismatch** (**3/50, `6.0%`**), **Business Reg ID Mismatch** (**2/50, `4.0%`**), and **GSTIN Mismatch** (**2/50, `4.0%`**).

2. **Q: How did you stop the AI from hallucinating missing numbers?**  
   **A:** In `v1.1`, I added an explicit negative constraint forbidding inference/0-coercion (`output null if absent`), backed by Stage 2 type checks and Stage 3 labeling missing pairs as `UNVERIFIABLE_MISSING_DATA` (verified on `APP_018` and `APP_035`).

3. **Q: Why did you build a 4-stage chain instead of 1 prompt?**  
   **A:** Chaining isolates PII scrubbing (`Stage 1`) *before* any LLM call, separates `main_form` vs `attachments` extraction (`Stage 2`) so conflicting figures don't overwrite each other, computes deterministic variances (`Stage 3`), and enforces a hard `PENDING_OFFICER_SIGN_OFF` guardrail (`Stage 4`).

4. **Q: What happens if PaySphere raises the turnover tolerance from `0%` to `5%`?**  
   **A:** Run `python3 src/viva_demo.py --app APP_002 --tolerance 5` live: numeric INR tolerance is dynamically re-evaluated, while **GSTIN, Registration ID, and Loan Tenure remain strict `0`-tolerance** and `approval_status` stays locked at `PENDING_OFFICER_SIGN_OFF`.

5. **Q: Why choose a Fast + Python Hybrid over pure DeepSeek-R1 for 500 packets/month?**  
   **A:** In the 4 historical manual browser runs, both achieved `100%` check accuracy on `v1.2`, with ChatGPT Fast **1.9x faster** (`13.4 s` vs `25.39 s`) on the 3-packet batch. Deterministic Python (`80.45 ms` across all 50 packets in `deterministic_python_fallback`) handles variance math and HITL guardrails with zero hallucination risk, reserving Reasoning R1 for complex escalations. (Live Python API comparison stays `NOT_EXECUTED_API_UNAVAILABLE` offline without `.env` keys.)
