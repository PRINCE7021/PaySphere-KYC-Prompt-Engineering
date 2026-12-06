"""PaySphere 4-Stage KYC & Loan Document Summary Pipeline (Case Study No. 67 - Variant B).

Orchestrates modular components across all four stages with strict input/output
validation gates after every step:
  Stage 1 (`pii_scrubber.py`): Anonymised input ingestion & PII scrubbing verification
  Stage 2 (`fact_extraction.py` + `llm_client.py`): LLM-assisted or deterministic fallback
      fact extraction using versioned prompts from `prompts/prompt_library.md`
  Stage 3 (`validation.py`): 9-item completeness & 5-pair cross-document consistency audit
  Stage 4 (`pipeline.py` + `validation.py`): Officer-ready summary generation locked at
      `approval_status: "PENDING_OFFICER_SIGN_OFF"`
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fact_extraction import extract_facts  # noqa: E402
from llm_client import LLMClient, LLMUnavailableError, PromptLibraryLoader  # noqa: E402
from pii_scrubber import PIIGateError, scrub_pii, verify_pii_gate  # noqa: E402
from validation import (  # noqa: E402
    PROHIBITED_DECISION_STRINGS,
    ValidationGateError,
    run_completeness_and_consistency,
    validate_stage_2,
    validate_stage_3,
    validate_stage_4,
)


BASE_DIR = Path(__file__).resolve().parent.parent
APPS_DIR = BASE_DIR / "data" / "synthetic_applications"
OUTPUTS_DIR = BASE_DIR / "outputs"
NOTES_DIR = OUTPUTS_DIR / "officer_notes"

logger = logging.getLogger("paysphere.pipeline")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.WARNING)


# ---------------------------------------------------------------------------
# Stage Wrappers (Preserve clean modular entrypoints & compatibility)
# ---------------------------------------------------------------------------

def run_stage_1(raw_text: str, application_id: str, require_all_sections: bool = True) -> Dict[str, Any]:
    """Stage 1: Scrub personal identifiers and enforce Gate 1."""
    return scrub_pii(raw_text, application_id, require_all_sections=require_all_sections)


def validate_stage_1(stage1_out: Dict[str, Any], require_all_sections: bool = True) -> None:
    """Validation Gate 1 wrapper."""
    verify_pii_gate(stage1_out, require_all_sections=require_all_sections)


def run_stage_2(
    stage1_out: Dict[str, Any],
    prompt_version: str = "v1.2",
    mode: str = "deterministic",
    llm_client: Optional[LLMClient] = None,
    prompt_loader: Optional[PromptLibraryLoader] = None,
) -> Dict[str, Any]:
    """Stage 2: Extract separated Main Form & Attachment facts + enforce Gate 2."""
    verify_pii_gate(stage1_out)
    stage2_out = extract_facts(
        stage1_out,
        prompt_version=prompt_version,
        mode=mode,
        llm_client=llm_client,
        prompt_loader=prompt_loader,
    )
    validate_stage_2(stage2_out)
    return stage2_out


def run_stage_3(
    stage2_out: Dict[str, Any],
    prompt_version: str = "v1.2",
    tolerance_pct: float = 0.0,
) -> Dict[str, Any]:
    """Stage 3: Completeness & 5-pair cross-document checks + enforce Gate 3."""
    return run_completeness_and_consistency(
        stage2_out,
        prompt_version=prompt_version,
        tolerance_pct=tolerance_pct,
    )


def _deterministic_summary(
    stage1_out: Dict[str, Any],
    stage2_out: Dict[str, Any],
    stage3_out: Dict[str, Any],
) -> Dict[str, Any]:
    """Generate deterministic officer summary text and verification action list."""
    mf = stage2_out["main_form"]
    comp = stage3_out["completeness_check"]
    discs = stage3_out["flagged_discrepancies"]
    overall = stage3_out["overall_verification_status"]

    action_items: List[str] = []
    for d in discs:
        action_items.append(f"Resolve cross-document discrepancy -> {d}")
    for m in comp["missing_fields"]:
        action_items.append(f"Obtain missing mandatory KYC field -> {m}")
    for md in comp.get("missing_documents", []):
        action_items.append(f"Obtain missing supporting attachment -> {md}")
    if not action_items:
        action_items.append("Confirm synthetic check pass and complete human credit officer sign-off.")

    turnover_str = (
        f"INR {mf['declared_annual_turnover_inr']:,}"
        if mf.get("declared_annual_turnover_inr") is not None
        else "MISSING (null)"
    )
    loan_str = (
        f"INR {mf['requested_loan_amount_inr']:,}"
        if mf.get("requested_loan_amount_inr") is not None
        else "MISSING (null)"
    )
    tenure_str = (
        f"{mf['requested_tenure_months']} months"
        if mf.get("requested_tenure_months") is not None
        else "MISSING (null)"
    )
    trade_name = mf.get("merchant_trade_name") or "[MISSING TRADE NAME]"
    locality = mf.get("locality") or "Bengaluru"

    summary = (
        f"Merchant {trade_name} ({stage1_out['merchant_alias']}, {locality}, Bengaluru) "
        f"submitted a loan request of {loan_str} over {tenure_str} against declared annual turnover of {turnover_str}. "
        f"Automated Stage 3 checks returned {overall} ({len(discs)} cross-document discrepancy/ies, "
        f"{comp['missing_count']} missing KYC/document item(s)). Final credit decision remains strictly locked for human officer review."
    )
    return {
        "executive_summary": summary,
        "action_items_for_officer": action_items,
        "summary_method": "deterministic_python_fallback",
        "llm_model": None,
    }


def run_stage_4(
    stage1_out: Dict[str, Any],
    stage2_out: Dict[str, Any],
    stage3_out: Dict[str, Any],
    mode: str = "deterministic",
    llm_client: Optional[LLMClient] = None,
    prompt_loader: Optional[PromptLibraryLoader] = None,
) -> Dict[str, Any]:
    """Stage 4: Generate officer-ready review brief with hard HITL approval lock."""
    mf = stage2_out["main_form"]
    comp = stage3_out["completeness_check"]
    discs = stage3_out["flagged_discrepancies"]

    issue_total = comp["missing_count"] + len(discs)
    if issue_total == 0:
        risk_rating = "LOW"
        next_action = "READY_FOR_OFFICER_SIGN_OFF"
    elif issue_total == 1:
        risk_rating = "MEDIUM"
        next_action = "OFFICER_VERIFICATION_AND_CLARIFICATION_REQUIRED"
    else:
        risk_rating = "HIGH"
        next_action = "ESCALATE_TO_SENIOR_UNDERWRITER_HOLD"

    summary_payload = _deterministic_summary(stage1_out, stage2_out, stage3_out)

    if mode in {"auto", "llm"}:
        loader = prompt_loader or PromptLibraryLoader()
        client = llm_client or LLMClient(role="fast")
        prompt_text = loader.render_prompt(
            "CHAIN_STAGE_4_OFFICER_SUMMARY",
            version="v1.2",
            APPLICATION_ID=stage1_out["application_id"],
            MERCHANT_ALIAS=stage1_out["merchant_alias"],
            STAGE_2_JSON=stage2_out,
            STAGE_3_JSON=stage3_out,
        )
        resp = client.complete_json(prompt_text)
        if resp.status == "OK" and isinstance(resp.parsed_json, dict):
            llm_summary = resp.parsed_json.get("executive_summary")
            llm_actions = resp.parsed_json.get("action_items_for_officer")
            valid_llm_s4 = (
                isinstance(llm_summary, str)
                and bool(llm_summary.strip())
                and isinstance(llm_actions, list)
                and len(llm_actions) > 0
            )
            if valid_llm_s4:
                summary_payload["executive_summary"] = llm_summary.strip()
                summary_payload["action_items_for_officer"] = [str(x) for x in llm_actions]
                summary_payload["summary_method"] = "llm_api"
                summary_payload["llm_model"] = resp.model_name
            elif mode == "llm":
                raise ValidationGateError(
                    "Stage 4 LLM response failed schema validation: missing non-empty executive_summary or action_items_for_officer."
                )
        elif mode == "llm":
            raise LLMUnavailableError(f"Stage 4 LLM summary failed ({resp.status}): {resp.error}")

    stage4_out = {
        "application_id": stage1_out["application_id"],
        "stage": "STAGE_4_OFFICER_SUMMARY",
        "merchant_alias": stage1_out["merchant_alias"],
        "merchant_trade_name": mf.get("merchant_trade_name"),
        "business_info": {
            "merchant_trade_name": mf.get("merchant_trade_name"),
            "city": mf.get("city", "Bengaluru"),
            "locality": mf.get("locality"),
            "business_category": mf.get("business_category"),
        },
        "approval_status": "PENDING_OFFICER_SIGN_OFF",
        "ai_decision_prohibited": True,
        "risk_rating": risk_rating,
        "recommended_next_action": next_action,
        "executive_summary": summary_payload["executive_summary"],
        "action_items_for_officer": summary_payload["action_items_for_officer"],
        "missing_fields": comp["missing_fields"],
        "missing_documents": comp.get("missing_documents", []),
        "cross_document_comparisons": stage3_out["cross_document_checks"],
        "detected_mismatches": discs,
        "source_evidence": stage2_out.get("extracted_fields", []),
        "audit_trail": {
            "stage_1_gate": stage1_out["gate_1_status"],
            "stage_2_gate": stage2_out["gate_2_status"],
            "stage_3_gate": stage3_out["gate_3_status"],
            "stage_4_gate": "PASS",
            "prompt_version": stage2_out["prompt_version"],
            "extraction_method": stage2_out.get("extraction_method", "deterministic_python_fallback"),
            "summary_method": summary_payload["summary_method"],
            "llm_model": stage2_out.get("llm_model") or summary_payload.get("llm_model"),
            "api_status": stage2_out.get("api_status", "NOT_CALLED_DETERMINISTIC"),
        },
        "gate_4_status": "PASS",
    }
    validate_stage_4(stage4_out)
    return stage4_out


def format_officer_note(s1: Dict[str, Any], s2: Dict[str, Any], s3: Dict[str, Any], s4: Dict[str, Any]) -> str:
    """Render a clean human-readable officer review note."""
    mf = s2["main_form"]
    cc = s3["cross_document_checks"]
    audit = s4["audit_trail"]
    lines = [
        "========================================================================",
        f"PAYSPHERE OFFICER KYC & LOAN REVIEW NOTE — {s4['application_id']}",
        "========================================================================",
        f"Merchant Alias     : {s4['merchant_alias']}",
        f"Trade Name         : {mf.get('merchant_trade_name')} ({mf.get('locality')}, Bengaluru)",
        f"Business Category  : {mf.get('business_category')}",
        f"Verification Status: {s3['overall_verification_status']}",
        f"Risk Rating        : {s4['risk_rating']}",
        f"Approval Lock      : {s4['approval_status']} (AI Auto-Decision Prohibited)",
        f"Extraction Method  : {audit['extraction_method']} (Model: {audit['llm_model'] or 'None / Deterministic Python'})",
        "------------------------------------------------------------------------",
        "EXTRACTED & CROSS-CHECKED FIGURES (MAIN FORM vs. ATTACHMENTS)",
        "------------------------------------------------------------------------",
        f"1. Annual Turnover : {cc['annual_turnover']['status']} | Form={cc['annual_turnover']['main_form_value']} | Bank={cc['annual_turnover']['attachment_value']} | Var={cc['annual_turnover']['variance_inr']}",
        f"2. Loan Amount     : {cc['loan_amount']['status']} | Form={cc['loan_amount']['main_form_value']} | Mandate={cc['loan_amount']['attachment_value']} | Var={cc['loan_amount']['variance_inr']}",
        f"3. Loan Tenure     : {cc['loan_tenure']['status']} | Form={cc['loan_tenure']['main_form_value']} | Mandate={cc['loan_tenure']['attachment_value']} | Var={cc['loan_tenure']['variance_months']}",
        f"4. GSTIN           : {cc['gstin_id']['status']} | Form={cc['gstin_id']['main_form_value']} | Cert={cc['gstin_id']['gst_certificate_value']}",
        f"5. Registration ID : {cc['registration_id']['status']} | Form={cc['registration_id']['main_form_value']} | RegDoc={cc['registration_id']['business_registration_value']}",
        "------------------------------------------------------------------------",
        f"COMPLETENESS CHECK : {s3['completeness_check']['status']} (Missing Fields: {s3['completeness_check']['missing_fields'] or 'None'} | Missing Docs: {s3['completeness_check'].get('missing_documents') or 'None'})",
        "------------------------------------------------------------------------",
        "EXECUTIVE SUMMARY:",
        s4["executive_summary"],
        "",
        "OFFICER ACTION ITEMS:",
    ]
    for idx, item in enumerate(s4["action_items_for_officer"], start=1):
        lines.append(f"  {idx}. {item}")
    lines.extend(
        [
            "------------------------------------------------------------------------",
            f"Pipeline Audit Gates: S1={s1['gate_1_status']} | S2={s2['gate_2_status']} | S3={s3['gate_3_status']} | S4={s4['gate_4_status']} | Prompt={audit['prompt_version']}",
            "Officer Sign-Off    : ___________________________   Date: ____________",
            "========================================================================",
        ]
    )
    return "\n".join(lines) + "\n"


def process_single_application(
    raw_text: str,
    application_id: str,
    prompt_version: str = "v1.2",
    mode: str = "deterministic",
    tolerance_pct: float = 0.0,
    llm_client: Optional[LLMClient] = None,
    prompt_loader: Optional[PromptLibraryLoader] = None,
) -> Dict[str, Any]:
    """Run all 4 chained stages on a single application with post-stage validation gates."""
    logger.info("Running Stage 1 PII scrubbing for %s", application_id)
    s1 = run_stage_1(raw_text, application_id)

    logger.info("Running Stage 2 fact extraction for %s (mode=%s, prompt=%s)", application_id, mode, prompt_version)
    s2 = run_stage_2(
        s1,
        prompt_version=prompt_version,
        mode=mode,
        llm_client=llm_client,
        prompt_loader=prompt_loader,
    )

    logger.info("Running Stage 3 completeness & consistency checks for %s", application_id)
    s3 = run_stage_3(s2, prompt_version=prompt_version, tolerance_pct=tolerance_pct)

    logger.info("Running Stage 4 officer summary & HITL gate for %s", application_id)
    s4 = run_stage_4(
        s1,
        s2,
        s3,
        mode=mode,
        llm_client=llm_client,
        prompt_loader=prompt_loader,
    )

    return {
        "application_id": application_id,
        "stage_1": s1,
        "stage_2": s2,
        "stage_3": s3,
        "stage_4": s4,
    }


def _write_csv_report(csv_path: Path, results: List[Dict[str, Any]]) -> None:
    fieldnames = [
        "application_id",
        "merchant_alias",
        "merchant_trade_name",
        "locality",
        "overall_verification_status",
        "risk_rating",
        "completeness_status",
        "missing_count",
        "missing_fields",
        "missing_documents",
        "discrepancy_count",
        "annual_turnover_status",
        "turnover_variance_inr",
        "loan_amount_status",
        "loan_amount_variance_inr",
        "loan_tenure_status",
        "loan_tenure_variance_months",
        "gstin_status",
        "registration_id_status",
        "extraction_method",
        "approval_status",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for res in results:
            s2 = res["stage_2"]
            s3 = res["stage_3"]
            s4 = res["stage_4"]
            cc = s3["cross_document_checks"]
            writer.writerow(
                {
                    "application_id": res["application_id"],
                    "merchant_alias": s4["merchant_alias"],
                    "merchant_trade_name": s2["main_form"].get("merchant_trade_name"),
                    "locality": s2["main_form"].get("locality"),
                    "overall_verification_status": s3["overall_verification_status"],
                    "risk_rating": s4["risk_rating"],
                    "completeness_status": s3["completeness_check"]["status"],
                    "missing_count": s3["completeness_check"]["missing_count"],
                    "missing_fields": "; ".join(s3["completeness_check"]["missing_fields"]),
                    "missing_documents": "; ".join(s3["completeness_check"].get("missing_documents", [])),
                    "discrepancy_count": s3["discrepancy_count"],
                    "annual_turnover_status": cc["annual_turnover"]["status"],
                    "turnover_variance_inr": cc["annual_turnover"]["variance_inr"],
                    "loan_amount_status": cc["loan_amount"]["status"],
                    "loan_amount_variance_inr": cc["loan_amount"]["variance_inr"],
                    "loan_tenure_status": cc["loan_tenure"]["status"],
                    "loan_tenure_variance_months": cc["loan_tenure"]["variance_months"],
                    "gstin_status": cc["gstin_id"]["status"],
                    "registration_id_status": cc["registration_id"]["status"],
                    "extraction_method": s2.get("extraction_method", "deterministic_python_fallback"),
                    "approval_status": s4["approval_status"],
                }
            )


def run_batch(
    prompt_version: str = "v1.2",
    write_outputs: bool = True,
    mode: str = "deterministic",
    tolerance_pct: float = 0.0,
    output_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Process all 50 synthetic applications and write JSON, CSVs, and officer notes."""
    txt_files = sorted(APPS_DIR.glob("APP_*.txt"))
    if not txt_files:
        raise FileNotFoundError(f"No synthetic application files found in {APPS_DIR}")

    client = LLMClient(role="fast") if mode in {"auto", "llm"} else None
    loader = PromptLibraryLoader()

    if mode == "auto" and client and not client.is_available():
        logger.warning(
            "LLM API credentials not configured in environment; running explicit deterministic_python_fallback."
        )

    results: List[Dict[str, Any]] = []
    for txt_path in txt_files:
        app_id = txt_path.stem
        raw_text = txt_path.read_text(encoding="utf-8")
        results.append(
            process_single_application(
                raw_text,
                app_id,
                prompt_version=prompt_version,
                mode=mode,
                tolerance_pct=tolerance_pct,
                llm_client=client,
                prompt_loader=loader,
            )
        )

    if write_outputs:
        target_out_dir = output_dir or OUTPUTS_DIR
        target_notes_dir = target_out_dir / "officer_notes"
        target_out_dir.mkdir(parents=True, exist_ok=True)
        target_notes_dir.mkdir(parents=True, exist_ok=True)

        compact_summaries = []
        for res in results:
            s1_compact = {k: v for k, v in res["stage_1"].items() if k != "sanitized_document_text"}
            compact_summaries.append(
                {
                    "application_id": res["application_id"],
                    "stage_1": s1_compact,
                    "stage_2": res["stage_2"],
                    "stage_3": res["stage_3"],
                    "stage_4": res["stage_4"],
                }
            )

        (target_out_dir / "all_50_summaries.json").write_text(
            json.dumps(compact_summaries, indent=2), encoding="utf-8"
        )

        # Write both canonical filenames for backward & prompt-spec compatibility
        _write_csv_report(target_out_dir / "completeness_and_failure_report.csv", results)
        _write_csv_report(target_out_dir / "completeness_report.csv", results)

        for res in results:
            note_text = format_officer_note(res["stage_1"], res["stage_2"], res["stage_3"], res["stage_4"])
            (target_notes_dir / f"{res['application_id']}_note.txt").write_text(note_text, encoding="utf-8")

        print(f"Processed {len(results)} applications (mode={mode}) -> {target_out_dir}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PaySphere 4-Stage KYC & Loan Pipeline.")
    parser.add_argument(
        "--prompt-version",
        choices=["v1.0", "v1.1", "v1.2"],
        default="v1.2",
        help="Prompt architecture version to execute (default: v1.2).",
    )
    parser.add_argument(
        "--mode",
        choices=["auto", "llm", "deterministic"],
        default="auto",
        help="Execution mode: auto (LLM if configured else deterministic fallback), llm (API required), or deterministic.",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.0,
        help="Numeric INR variance tolerance percentage (default: 0.0).",
    )
    args = parser.parse_args()
    results = run_batch(
        prompt_version=args.prompt_version,
        write_outputs=(args.prompt_version == "v1.2"),
        mode=args.mode,
        tolerance_pct=args.tolerance,
    )

    passed = sum(1 for r in results if r["stage_3"]["overall_verification_status"] == "ALL_CHECKS_PASSED")
    flagged = len(results) - passed
    methods = sorted({r["stage_2"]["extraction_method"] for r in results})
    print(
        f"Prompt Version {args.prompt_version} (methods={methods}): "
        f"{passed} passed, {flagged} flagged/incomplete out of {len(results)}."
    )


if __name__ == "__main__":
    main()
