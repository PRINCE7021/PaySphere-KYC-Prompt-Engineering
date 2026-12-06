# Fast Model vs. Reasoning-Oriented Model Comparison Report

> **Methodological Transparency:** Live Python API evaluations and historical manual browser experiments (`evidence/live_browser_runs.json`) are reported separately. Whenever API keys are not configured in `.env`, automated API rows are explicitly recorded as `NOT_EXECUTED_API_UNAVAILABLE`.

## 1. Automated Python API Benchmark Status

| Channel | Model | Version / Provider | Date | Status | Latency (ms) | Tokens | JSON Valid | Notes |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| `python_api_fast` | `gpt-4o-mini` | `openai_compatible` | 2026-12-06 | `NOT_EXECUTED_API_UNAVAILABLE` | NOT_EXECUTED | NOT_EXECUTED | NOT_EXECUTED | No valid API key configured for role='fast'. Configure `.env` to execute live API benchmark. |
| `python_api_reasoning` | `deepseek-reasoner` | `deepseek` | 2026-12-06 | `NOT_EXECUTED_API_UNAVAILABLE` | NOT_EXECUTED | NOT_EXECUTED | NOT_EXECUTED | No valid API key configured for role='reasoning'. Configure `.env` to execute live API benchmark. |

## 2. Historical Manual Browser Experiments (`evidence/live_browser_runs.json`)

| Run Channel | Platform | Mode | Date | Measured Latency | JSON Valid | Accuracy & Observations |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `manual_browser_session (historical)` | **ChatGPT** | Auto (Fast Model, Free Tier, Think OFF) | 2026-12-06 | `13.4 s` | PASS | 15/15 cross-document checks + 1/1 missing KYC field (100%) — Inputs=['APP_002', 'APP_003', 'APP_004']; Assigned HIGH risk to APP_003 (2 mandate discrepancies). Followed PENDING_OFFICER_SIGN_OFF lock strictly. |
| `manual_browser_session (historical)` | **DeepSeek** | DeepThink (R1 Reasoning Model ON) | 2026-12-06 | `25.39 s` | PASS | 15/15 cross-document checks + 1/1 missing KYC field (100%) — Inputs=['APP_002', 'APP_003', 'APP_004']; Explicitly reasoned step-by-step across all 3 packets for 10s; assigned MEDIUM risk to APP_003 since KYC was complete despite 2 mandate mismatches. Caught 1068 vs 1086 digit transposition. |
| `manual_browser_session (historical)` | **ChatGPT** | Auto (Fast Model, Free Tier, Think OFF) | 2026-12-06 | `5.74 s` | PASS | 5/5 MATCH, COMPLETE KYC, LOW risk, PENDING_OFFICER_SIGN_OFF — Inputs=['APP_001']; Deterministic JSON schema match against local Stage 2-4 contract. |
| `manual_browser_session (historical)` | **DeepSeek** | DeepThink (R1 Reasoning Model ON) | 2026-12-06 | `4.25 s` | PASS | 5/5 MATCH, COMPLETE KYC, LOW risk, PENDING_OFFICER_SIGN_OFF — Inputs=['APP_001']; Brief 1s reasoning trace on clean single packet; identical verification status & schema to ChatGPT Run 3 and local v1.2 pipeline. |

## 3. Hybrid Architecture Recommendation
- **Python Handles:** Stage 1 PII scrubbing & regex gates, exact INR/%/month arithmetic, normalized identifier equality (`1068` vs `1086`), objective `risk_rating` rules, and the mandatory `PENDING_OFFICER_SIGN_OFF` lock.
- **LLMs Handle:** Unstructured document extraction (`Stage 2`), contextual interpretation, officer narrative drafting (`Stage 4`), and reasoning escalation on ambiguous multi-document anomalies.
