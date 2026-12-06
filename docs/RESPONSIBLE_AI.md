# Responsible AI, Security & Governance Review — PaySphere Case Study No. 67

**Student:** Prince Singh | **Roll No:** `150096725168` | **Institution:** ITM Skills University

---

## 1. Data Privacy & PII Protection Architecture

- **Synthetic Data Only (`Zero Real PII`):** All 50 loan packets (`APP_001` – `APP_050`) were generated deterministically via `src/generate_synthetic_data.py` using Python `faker` (`en_IN`, `seed=42`) with non-routable placeholders (`@example.invalid`, `+91-90000-*`, `29SYNTH*`, `XXXX-4101`). No real PaySphere customer, PAN, Aadhaar, or bank records exist in this repository.
- **Stage 1 PII Scrubber & Fail-Closed Gate (`src/pii_scrubber.py`):** Before Stage 2 (or any outbound cloud LLM API request) runs, `scrub_pii()` strips:
  - Labeled personal contact / signatory fields (`Applicant Contact Name`, `Director Name`, `Owner Name`, `Proprietor Name`, `Authorized Signatory`)
  - Email addresses (`[REDACTED_EMAIL]`)
  - Multi-format Indian phone numbers (`+91-...`, `10-digit mobile` -> `[REDACTED_PHONE]`)
  - Tax reference / PAN / Aadhaar patterns (`[REDACTED_TAX_REF]`)
  - UPI IDs (`...@upi`, `...@okicici`, etc. -> `[REDACTED_UPI_ID]`)
  - Unmasked 9–18 digit bank account numbers (`[REDACTED_BANK_ACCOUNT]`, while preserving pre-masked `XXXX-4101`) and IFSC codes (`[REDACTED_IFSC]`)
- **Fail-Closed Verification (`verify_pii_gate`):** Any residual email, phone, PAN, Aadhaar, or UPI match raises `PIIGateError`, halting downstream execution immediately.
- **Explicit Regex Limitation Disclosure:** Regex and labeled-field matching cannot reliably detect arbitrary unstructured person names embedded mid-sentence inside free-form narratives. Production deployment requires statistical Named Entity Recognition (NER) alongside enterprise Zero-Data-Retention (ZDR) API contracts or VPC-hosted models.

---

## 2. Hallucination Controls, Provenance & Bias Mitigation

- **No Silent Zero-Coercion:** Under `v1.1`/`v1.2`, missing values marked `[NOT PROVIDED]` must stay `null` rather than being guessed or defaulted to `0`. Missing pairs produce `UNVERIFIABLE_MISSING_DATA` rather than false discrepancy flags.
- **Field-Level Provenance (`extracted_fields`):** Stage 2 records `source_document`, `source_evidence`, `extraction_status`, and `confidence` alongside extracted values so underwriters can verify exact source lines rather than trusting opaque summaries.
- **Bias & Fairness Guardrail:** Prompts prohibit socioeconomic, regional, locality, or name-based scoring. Both Stage 3 verification and Stage 4 `risk_rating` depend solely on numerical INR/% variances, strict identifier equality, and mandatory document completeness.

---

## 3. Human-in-the-Loop (HITL) Governance

- **Selected Pattern: Human-in-the-Loop (`PENDING_OFFICER_SIGN_OFF`):** Every Stage 4 output carries `approval_status = "PENDING_OFFICER_SIGN_OFF"` and `ai_decision_prohibited = true`.
- **Gate 4 Enforcement (`validate_stage_4`):** Raises `ValidationGateError` if `approval_status` is altered or if officer notes contain prohibited automated decision strings (`APPROVED`, `AUTO_APPROVED`, `LOAN_REJECTED`, `REJECTED_BY_AI`, etc.).
- **Why NOT Human-on-the-Loop or Human-out-of-the-Loop:** Under RBI Digital Lending and credit underwriting accountability requirements, autonomous AI approval creates systemic fraud risk and autonomous rejection creates regulatory adverse-action risk. AI must strictly perform *triage and discrepancy surfacing*, never credit decisions.

---

## 4. Technical Limitations & Mandatory Disclosures

1. **OCR Is NOT Implemented:** All ingestion expects machine-readable text (`.txt` / `.json`). Scanned PDFs, photographed bank statements, and images are **unsupported** without adding an upstream OCR stage.
2. **External API Credentials Separation:** API keys are loaded dynamically from `.env` (`LLM_API_KEY`, `REASONING_API_KEY`) and excluded via `.gitignore`. Without `.env`, live LLM API benchmarks log `NOT_EXECUTED_API_UNAVAILABLE` rather than mocking success.
3. **Mandatory AI-Use Disclosure:** This study utilized **ChatGPT (OpenAI Free Tier Auto)** for Historical Live Browser Benchmark Runs 1 & 3 and **DeepSeek-R1 (DeepThink)** for Historical Live Browser Benchmark Runs 2 & 4. All Python pipeline code, modular validation, synthetic data generation, unit tests, and PDF report compilation were executed locally and verified in Python.

---

## 5. Production Readiness Verdict — Conditional **GO**

The PaySphere KYC & Loan Document Summary Assistant earns a **Conditional GO** for human-assisted internal triage **only when all 4 safeguards remain enforced**:
1. Real credit approvals/rejections remain strictly locked behind `PENDING_OFFICER_SIGN_OFF` human sign-off.
2. Stage 1 PII scrubbing (`Gate 1`) runs prior to every cloud request, supplemented by NER before real customer intake.
3. Enterprise deployments run either inside PaySphere's own VPC (self-hosted open-weights models) or under signed Zero-Data-Retention API agreements.
4. Scanned PDF packets pass through a dedicated validated Stage 0 OCR layout parser before entering this pipeline.
