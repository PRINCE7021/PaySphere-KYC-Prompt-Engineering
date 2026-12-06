# Responsible AI Review & Governance — PaySphere (Case Study No. 67, Variant B)

**Student:** Prince Singh | **Roll No:** `150096725168` | **Course:** B.Tech CSE — AI and Prompt Engineering  
**Organization Context:** PaySphere (Digital Lending & Payments, Bengaluru)

---

## 1. Bias & Fairness Analysis
- **Locality & Category Neutrality:** The 50 synthetic applications span 12 Bengaluru localities (e.g., Indiranagar, Koramangala, Whitefield, Jayanagar, HSR Layout) and 8 merchant categories (Kirana, Cloud Kitchen, Electronics, Apparel, Pharmacy, B2B Logistics, Bakery, Hardware). Stage 3 cross-document checks and Stage 4 risk tiering (`LOW` / `MEDIUM` / `HIGH`) depend strictly on objective arithmetic variances and missing mandatory KYC documents — never on trade name, owner demographic markers, or locality.
- **Mitigation of LLM Risk Calibration Drift:** During live testing on `APP_003` (Deccan Supply Co), ChatGPT (`Auto`) assigned `HIGH` risk for 2 mandate discrepancies whereas DeepSeek-R1 assigned `MEDIUM` risk because KYC was complete. To prevent inconsistent severity bias across models, the production pipeline computes `risk_rating` deterministically in Python from issue count (`0` -> `LOW`, `1` -> `MEDIUM`, `2+` -> `HIGH`).

## 2. Data Privacy & Secrets Hygiene
- **Strictly Synthetic Dataset:** All 50 merchant applications in `data/synthetic_applications/` were generated with Python `faker` (`seed=42`) using fictional Bengaluru trade names, `.invalid` email domains (`@example.invalid`), test phone ranges (`+91-90000-10xxx`), and synthetic registration prefixes (`29SYNTH...`, `UDYAM-KA-BLR-...`). Zero real customer PII, Aadhaar/PAN records, bank accounts, passwords, or API keys exist anywhere in the codebase or Git history.
- **Stage 1 Pre-LLM Redaction Boundary (`src/pii_scrubber.py`):** Even synthetic contact metadata (`owner_name`, `email`, `phone`, `masked_pan`, plus optional director/owner/signatory labels, UPI handles, IFSC codes, and unmasked 9–18 digit bank accounts) is scrubbed by `scrub_pii()` into `[REDACTED_*]` tokens and verified by `verify_pii_gate()` (Validation Gate 1) **before** any packet text reaches external LLMs. *(Limitation: pattern/label regex does not replace statistical NER for arbitrary free-text names in production.)*

## 3. Copyright & Intellectual Property
- All prompts, synthetic datasets, Python pipeline code, evaluation scripts, and markdown/PDF documentation are original student deliverables authored for ITM Skills University Case Study No. 67 (Variant B).
- No proprietary third-party banking templates, copyrighted datasets, or closed-source customer records were ingested or reproduced.

## 4. Human Oversight Level Justification (**Human-in-the-Loop**)
- **Chosen Oversight Level:** **Human-in-the-Loop (HITL)** — explicitly NOT Human-on-the-Loop or Human-out-of-the-Loop.
- **Why HITL is Mandatory:**
  1. **Regulatory & Financial Accountability:** Under RBI Digital Lending Directions, credit underwriting and KYC rejection/approval decisions require traceable human accountability; delegating binding sanction or rejection decisions to an LLM is non-compliant.
  2. **Legitimate Merchant Explanations:** A cross-document discrepancy (such as `APP_003`'s ₹17L form request vs. ₹14L NACH mandate, or `APP_004`'s transposed registration digits `1068` vs `1086`) may be an honest clerical typo rather than fraud; an officer must contact the merchant to verify and obtain corrected mandates rather than auto-rejecting.
  3. **Programmatic Enforcement (`validate_stage_4`):** Every output is strictly locked to `"approval_status": "PENDING_OFFICER_SIGN_OFF"` and `"ai_decision_prohibited": true` (`50/50` verified in `outputs/validation_metrics.json`). Any appearance of `AUTO_APPROVED`, `LOAN_APPROVED`, `AUTO_REJECTED`, or `APPLICATION_REJECTED` triggers a hard `ValidationGateError` halt.

## 5. Mandatory AI-Use Transparency Disclosure
In accordance with academic integrity and Responsible AI standards, all AI tools used in evaluating and verifying this project are disclosed below:
- **ChatGPT (OpenAI Free Tier — `Auto` Fast Model):** Used via built-in browser (Temporary Chat OFF) for Live Benchmark Run 1 (3 tricky synthetic packets) and Live Benchmark Run 3 (Case #01 `APP_001` JSON consistency verification).
- **DeepSeek-R1 (`DeepThink` Reasoning Model):** Used via built-in browser for Live Benchmark Run 2 (3 tricky synthetic packets with 10s reasoning trace) and Live Benchmark Run 4 (Case #01 `APP_001` JSON consistency verification).
- All Python pipeline code, synthetic `faker` data generation, 50-case bulk evaluations, 30-case ground-truth scoring, and statistical aggregations were computed deterministically in Python (`src/pipeline.py` and `src/evaluate_benchmark.py`), with full-resolution screenshots archived in `evidence/screenshots/`.

- **OCR & Live Credential Boundaries:** This system ingests structured digital text/JSON only (**OCR is NOT implemented**; scanned PDFs and image attachments are unsupported without Stage 0 OCR). API credentials live strictly outside version control in `.env` (`.env.example` template provided); offline runs report `NOT_EXECUTED_API_UNAVAILABLE` rather than mocking live API results. For full security & governance controls, see [`docs/RESPONSIBLE_AI.md`](RESPONSIBLE_AI.md).

## 6. Deployment Verdict: **CONDITIONAL GO (Pilot Shadow Mode)**
- **Decision:** **GO for Human-in-the-Loop Officer Triage Pilot**; **NO-GO for Autonomous Credit Decisioning**.
- **Conditions Prior to Production Scale (500 packets/month):**
  1. Deploy behind an enterprise Zero-Data-Retention (ZDR) API or local/VPC-hosted inference endpoint rather than consumer web UIs before touching real customer documents.
  2. Retain deterministic Python Gate 1 (PII scrub), Gate 2 (type/null checks), Gate 3 (arithmetic variance checks), and Gate 4 (`PENDING_OFFICER_SIGN_OFF` lock) as non-bypassable code boundaries around LLM extraction.
  3. Track officer override rates weekly to audit prompt drift and monitor false-positive discrepancy rates.
