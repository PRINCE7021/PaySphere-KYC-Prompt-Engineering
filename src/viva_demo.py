"""Interactive Live Viva Demo for PaySphere Case Study No. 67 (Variant B).

Demonstrates the 4-stage KYC & loan verification pipeline live on any synthetic
merchant packet (APP_001..APP_050) without modifying saved dataset/output files:
  1. Stage 1 (`pii_scrubber.py`): Displays PII-scrubbed input & redaction count
  2. Stage 2 (`fact_extraction.py`): Displays separated `main_form` vs `attachments`
     JSON, provenance evidence, and extraction method (`llm_api` vs `deterministic_python_fallback`)
  3. Stage 3 (`validation.py`): Evaluates cross-document discrepancies under a
     live-configurable INR variance tolerance threshold (`0%` vs `5%` vs custom %)
  4. Stage 4 (`pipeline.py`): Displays officer summary locked at `PENDING_OFFICER_SIGN_OFF`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from llm_client import LLMUnavailableError  # noqa: E402
from pii_scrubber import PIIGateError  # noqa: E402
from pipeline import APPS_DIR, run_stage_1, run_stage_2, run_stage_3, run_stage_4  # noqa: E402
from validation import ValidationGateError, run_completeness_and_consistency  # noqa: E402


def _normalize_app_id(raw_input_id: str) -> str:
    """Convert '1', '01', or 'app_001' into canonical 'APP_001'."""
    cleaned = raw_input_id.strip().upper()
    if cleaned.isdigit():
        return f"APP_{int(cleaned):03d}"
    if cleaned.startswith("APP_") and cleaned[4:].isdigit():
        return f"APP_{int(cleaned[4:]):03d}"
    return cleaned


def apply_dynamic_tolerance(stage3_base: Dict[str, Any], tolerance_pct: float) -> Dict[str, Any]:
    """Re-evaluate numeric INR checks (turnover, loan amount) under custom tolerance %.

    ID checks (GSTIN, Registration ID) and loan tenure remain strictly 0-tolerance.
    """
    updated = json.loads(json.dumps(stage3_base))
    checks = updated["cross_document_checks"]
    new_flags: List[str] = []

    for key, label in (
        ("annual_turnover", "annual_turnover"),
        ("loan_amount", "loan_amount"),
    ):
        chk = checks[key]
        var_pct = chk.get("variance_pct")
        if chk["status"] in {"UNVERIFIABLE_MISSING_DATA", "MISSING_MANDATORY_FIELD"} or var_pct is None:
            continue
        abs_pct = abs(float(var_pct))
        if chk["variance_inr"] == 0:
            chk["status"] = "MATCH"
        elif abs_pct <= tolerance_pct:
            chk["status"] = f"MATCH_WITHIN_{tolerance_pct:g}%_TOLERANCE"
        else:
            chk["status"] = "DISCREPANCY_FLAGGED"
            new_flags.append(
                f"{label}: Form INR {chk['main_form_value']:,} vs Attachment INR {chk['attachment_value']:,} "
                f"(variance INR {chk['variance_inr']:,}, {chk['variance_pct']}%, exceeds {tolerance_pct:g}% tolerance)"
            )

    tenure_chk = checks["loan_tenure"]
    if tenure_chk["status"] == "DISCREPANCY_FLAGGED":
        new_flags.append(
            f"loan_tenure: Form {tenure_chk['main_form_value']} months vs Mandate {tenure_chk['attachment_value']} months "
            f"(variance {tenure_chk['variance_months']} months)"
        )

    gstin_chk = checks["gstin_id"]
    if gstin_chk["status"] == "DISCREPANCY_FLAGGED":
        new_flags.append(
            f"gstin_id: Form '{gstin_chk['main_form_value']}' vs GST Certificate '{gstin_chk['gst_certificate_value']}'"
        )

    reg_chk = checks["registration_id"]
    if reg_chk["status"] == "DISCREPANCY_FLAGGED":
        new_flags.append(
            f"registration_id: Form '{reg_chk['main_form_value']}' vs Business Reg Doc '{reg_chk['business_registration_value']}'"
        )

    updated["tolerance_pct_applied"] = tolerance_pct
    updated["flagged_discrepancies"] = new_flags
    updated["discrepancy_count"] = len(new_flags)

    has_disc = len(new_flags) > 0
    has_missing = updated["completeness_check"]["missing_count"] > 0
    if has_disc and has_missing:
        updated["overall_verification_status"] = "FLAGGED_AND_INCOMPLETE"
    elif has_disc:
        updated["overall_verification_status"] = "FLAGGED_DISCREPANCY"
    elif has_missing:
        updated["overall_verification_status"] = "INCOMPLETE_KYC"
    else:
        updated["overall_verification_status"] = "ALL_CHECKS_PASSED"

    return updated


def run_demo_case(
    app_id: str,
    tolerance_pct: float = 0.0,
    show_scrubbed_text: bool = True,
    mode: str = "auto",
) -> None:
    """Execute and print all 4 stages for one application under the requested tolerance."""
    app_id = _normalize_app_id(app_id)
    app_path = APPS_DIR / f"{app_id}.txt"
    if not app_path.exists():
        print(f"[ERROR] Application file not found: {app_path} (valid range: APP_001 to APP_050)")
        return

    raw_text = app_path.read_text(encoding="utf-8")
    try:
        s1 = run_stage_1(raw_text, app_id)
        s2 = run_stage_2(s1, prompt_version="v1.2", mode=mode)
        s3 = run_completeness_and_consistency(s2, prompt_version="v1.2", tolerance_pct=tolerance_pct)
        s4 = run_stage_4(s1, s2, s3, mode=mode)
    except (LLMUnavailableError, ValidationGateError, PIIGateError) as exc:
        print(f"[BLOCKED] Pipeline halted cleanly for {app_id} (mode={mode}): {exc}")
        return

    print("\n" + "=" * 76)
    print(f"PAYSPHERE LIVE VIVA DEMO — {app_id} | INR Variance Tolerance: {tolerance_pct:g}% | Mode: {mode}")
    print("=" * 76)

    print("\n[STAGE 1] PII SCRUBBING & GATE 1 VERIFICATION")
    print(f"  Merchant Alias   : {s1['merchant_alias']}")
    print(f"  Redactions       : {json.dumps(s1['redactions_applied'])}")
    print(f"  Gate 1 Status    : {s1['gate_1_status']}")
    if show_scrubbed_text:
        print("\n  --- Sanitized Document Input (sent to Stage 2) ---")
        for line in s1["sanitized_document_text"].splitlines()[:18]:
            print(f"  {line}")
        print("  ... [remaining attachment lines verified] ...")

    print(f"\n[STAGE 2] EXTRACTED JSON (Method: {s2['extraction_method']} | API Status: {s2['api_status']})")
    print(json.dumps({"main_form": s2["main_form"], "attachments": s2["attachments"]}, indent=2))

    print(f"\n[STAGE 3] CROSS-DOCUMENT AUDIT (INR Tolerance = {tolerance_pct:g}%; IDs & Tenure = 0% Strict)")
    print(
        f"  Completeness     : {s3['completeness_check']['status']} | "
        f"Missing Fields: {s3['completeness_check']['missing_fields']} | "
        f"Missing Docs: {s3['completeness_check'].get('missing_documents', [])}"
    )
    for chk_name, chk_data in s3["cross_document_checks"].items():
        print(f"  - {chk_name:16s}: {json.dumps(chk_data)}")
    print(f"  Flagged Issues   : {s3['flagged_discrepancies'] or ['None']}")
    print(f"  Overall Verdict  : {s3['overall_verification_status']}")

    print("\n[STAGE 4] OFFICER SUMMARY & HUMAN-IN-THE-LOOP GUARDRAIL")
    print(f"  Risk Rating      : {s4['risk_rating']}")
    print(f"  Approval Status  : {s4['approval_status']} (ai_decision_prohibited={s4['ai_decision_prohibited']})")
    print(f"  Next Action      : {s4['recommended_next_action']}")
    print(f"  Executive Note   : {s4['executive_summary']}")
    print("=" * 76 + "\n")


def interactive_loop(mode: str = "auto") -> None:
    """Run an interactive viva prompt loop for live examiner demonstration."""
    print("\nPaySphere KYC & Loan Summary Assistant — Interactive Viva Demo (Case Study No. 67, Variant B)")
    print("Tip: Try APP_001 (clean), APP_002 (turnover -22.04% + missing cheque), APP_003 (loan/tenure), APP_004 (reg ID 1068 vs 1086), or APP_018 (null tenure).")
    while True:
        raw_id = input("\nEnter Application ID (APP_001..APP_050 or 1..50, or 'q' to quit) [APP_002]: ").strip()
        if raw_id.lower() in {"q", "quit", "exit"}:
            print("Exiting Viva Demo. Approval guardrail stayed locked at PENDING_OFFICER_SIGN_OFF.")
            break
        app_id = raw_id or "APP_002"

        raw_tol = input("Enter INR variance tolerance % (e.g., 0 for strict, 5 for 5%) [0]: ").strip()
        try:
            tol = float(raw_tol) if raw_tol else 0.0
            if tol < 0:
                raise ValueError("Tolerance cannot be negative.")
        except ValueError as exc:
            print(f"[ERROR] Invalid tolerance '{raw_tol}': {exc}")
            continue

        run_demo_case(app_id, tolerance_pct=tol, show_scrubbed_text=True, mode=mode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive Live Viva Demo for PaySphere Case Study 67.")
    parser.add_argument("--app", type=str, default=None, help="Application ID (e.g. APP_002) for single-run mode.")
    parser.add_argument("--tolerance", type=float, default=0.0, help="INR variance tolerance percentage (default: 0.0).")
    parser.add_argument("--mode", choices=["auto", "llm", "deterministic"], default="auto", help="Extraction mode.")
    parser.add_argument("--hide-text", action="store_true", help="Hide Stage 1 sanitized text preview.")
    args = parser.parse_args()

    if args.app:
        run_demo_case(args.app, tolerance_pct=args.tolerance, show_scrubbed_text=not args.hide_text, mode=args.mode)
    else:
        interactive_loop(mode=args.mode)


if __name__ == "__main__":
    main()
