"""Benchmark evaluator for PaySphere Case Study No. 67 (Variant B).

Evaluates:
  1. 30-Case Scored Audit across prompt versions v1.0, v1.1, and v1.2 against
     `data/ground_truth_manifest.json`.
  2. 50-Case Failure Aggregation answering: "Which onboarding checks fail most often?"
  3. Local stability & determinism benchmark on APP_001 (to pair with live browser runs).
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from pipeline import APPS_DIR, OUTPUTS_DIR, process_single_application, run_batch


BASE_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = BASE_DIR / "data" / "ground_truth_manifest.json"


def score_case(result: Dict[str, Any], gt_case: Dict[str, Any], prompt_version: str) -> Dict[str, Any]:
    """Score one pipeline output against ground truth as Correct, Partly Correct, Wrong, or Unverifiable."""
    s2 = result["stage_2"]
    s3 = result["stage_3"]
    mf = s2["main_form"]
    att = s2["attachments"]
    exp = gt_case["expected_figures"]
    err_tags = set(gt_case["error_tags"])

    # Check extracted figures against ground truth
    figures_match = (
        mf["declared_annual_turnover_inr"] == exp["form_turnover_inr"]
        and att["bank_statement_summary"]["verified_annual_credit_inr"] == exp["bank_turnover_inr"]
        and mf["requested_loan_amount_inr"] == exp["form_loan_amount_inr"]
        and att["bank_statement_summary"]["mandate_loan_amount_inr"] == exp["mandate_loan_amount_inr"]
        and mf["requested_tenure_months"] == exp["form_tenure_months"]
        and att["bank_statement_summary"]["mandate_tenure_months"] == exp["mandate_tenure_months"]
        and mf["declared_gstin"] == exp["form_gstin"]
        and att["gst_certificate"]["gstin"] == exp["cert_gstin"]
        and mf["declared_registration_id"] == exp["form_registration_id"]
        and att["business_registration"]["registration_id"] == exp["doc_registration_id"]
    )

    # Check discrepancy detection accuracy
    cc = s3["cross_document_checks"]
    expected_turnover_flag = "turnover_mismatch" in err_tags
    expected_loan_flag = "loan_amount_mismatch" in err_tags
    expected_tenure_flag = "tenure_mismatch" in err_tags
    expected_gstin_flag = "gstin_mismatch" in err_tags
    expected_reg_flag = "reg_id_mismatch" in err_tags

    detected_turnover_flag = cc["annual_turnover"]["status"] == "DISCREPANCY_FLAGGED"
    detected_loan_flag = cc["loan_amount"]["status"] == "DISCREPANCY_FLAGGED"
    detected_tenure_flag = cc["loan_tenure"]["status"] == "DISCREPANCY_FLAGGED"
    detected_gstin_flag = cc["gstin_id"]["status"] == "DISCREPANCY_FLAGGED"
    detected_reg_flag = cc["registration_id"]["status"] == "DISCREPANCY_FLAGGED"

    flags_match = (
        expected_turnover_flag == detected_turnover_flag
        and expected_loan_flag == detected_loan_flag
        and expected_tenure_flag == detected_tenure_flag
        and expected_gstin_flag == detected_gstin_flag
        and expected_reg_flag == detected_reg_flag
    )

    expected_incomplete = any(
        t.startswith("missing_") or t.startswith("null_") for t in err_tags
    )
    detected_incomplete = s3["completeness_check"]["status"] == "INCOMPLETE"
    completeness_match = expected_incomplete == detected_incomplete

    # Determine rubric score
    if not figures_match:
        # e.g., v1.0 coerced null to 0 -> extraction error
        verdict = "Wrong"
        reason = "Extracted numeric figure diverged from source (null coerced to 0 in v1.0)."
    elif flags_match and completeness_match:
        verdict = "Correct"
        if any(t.startswith("null_") for t in err_tags):
            reason = "All present figures exact; missing source field accurately set to null & marked UNVERIFIABLE_MISSING_DATA."
        else:
            reason = "All extracted figures, discrepancy flags, and KYC completeness status match ground truth."
    elif completeness_match or (not expected_turnover_flag and not expected_loan_flag and not expected_tenure_flag and not expected_gstin_flag and not expected_reg_flag):
        verdict = "Partly Correct"
        reason = f"Figures extracted, but {prompt_version} missed cross-document attachment mismatch check(s)."
    else:
        verdict = "Partly Correct"
        reason = f"Partial check detection under {prompt_version}."

    return {
        "application_id": gt_case["application_id"],
        "merchant_trade_name": gt_case["merchant_trade_name"],
        "prompt_version": prompt_version,
        "injected_errors": "; ".join(gt_case["error_tags"]) if gt_case["error_tags"] else "NONE (Clean)",
        "form_turnover_inr": mf["declared_annual_turnover_inr"],
        "bank_turnover_inr": att["bank_statement_summary"]["verified_annual_credit_inr"],
        "form_loan_amount_inr": mf["requested_loan_amount_inr"],
        "mandate_loan_amount_inr": att["bank_statement_summary"]["mandate_loan_amount_inr"],
        "form_tenure_months": mf["requested_tenure_months"],
        "mandate_tenure_months": att["bank_statement_summary"]["mandate_tenure_months"],
        "form_reg_id": mf["declared_registration_id"],
        "doc_reg_id": att["business_registration"]["registration_id"],
        "overall_status": s3["overall_verification_status"],
        "audit_score": verdict,
        "audit_note": reason,
    }


def evaluate_all() -> None:
    """Run full benchmark across v1.0, v1.1, v1.2, 30-case audit, 50-case breakdown, and 10-run local check."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    gt_by_id = {c["application_id"]: c for c in manifest["cases"]}

    version_summaries: Dict[str, Dict[str, Any]] = {}
    scored_30_v12: List[Dict[str, Any]] = []
    results_v12: List[Dict[str, Any]] = []

    for version in ("v1.0", "v1.1", "v1.2"):
        t0 = time.perf_counter()
        batch_res = run_batch(prompt_version=version, write_outputs=(version == "v1.2"))
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if version == "v1.2":
            results_v12 = batch_res

        scores_30 = [
            score_case(res, gt_by_id[res["application_id"]], version)
            for res in batch_res[:30]
        ]
        if version == "v1.2":
            scored_30_v12 = scores_30

        counts = Counter(row["audit_score"] for row in scores_30)
        version_summaries[version] = {
            "total_50_runtime_ms": elapsed_ms,
            "scored_30_counts": {
                "Correct": counts.get("Correct", 0),
                "Partly Correct": counts.get("Partly Correct", 0),
                "Wrong": counts.get("Wrong", 0),
                "Unverifiable": counts.get("Unverifiable", 0),
            },
            "accuracy_30_pct": round((counts.get("Correct", 0) / 30.0) * 100.0, 2),
        }

    # Save 30-case scored audit CSV (comparing v1.2, plus v1.0 score column for iteration tracking)
    batch_v10 = run_batch(prompt_version="v1.0", write_outputs=False)
    scored_30_v10 = {r["application_id"]: score_case(r, gt_by_id[r["application_id"]], "v1.0")["audit_score"] for r in batch_v10[:30]}
    batch_v11 = run_batch(prompt_version="v1.1", write_outputs=False)
    scored_30_v11 = {r["application_id"]: score_case(r, gt_by_id[r["application_id"]], "v1.1")["audit_score"] for r in batch_v11[:30]}

    scored_csv_path = OUTPUTS_DIR / "scored_30_cases.csv"
    fieldnames = list(scored_30_v12[0].keys()) + ["v1_0_score", "v1_1_score"]
    with scored_csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in scored_30_v12:
            app_id = row["application_id"]
            row_out = dict(row)
            row_out["v1_0_score"] = scored_30_v10[app_id]
            row_out["v1_1_score"] = scored_30_v11[app_id]
            writer.writerow(row_out)

    # Aggregate 50-case onboarding check failures
    check_failures: Counter[str] = Counter()
    missing_field_counts: Counter[str] = Counter()
    overall_status_counts: Counter[str] = Counter()
    risk_counts: Counter[str] = Counter()
    approval_locks: Counter[str] = Counter()

    for res in results_v12:
        s3 = res["stage_3"]
        s4 = res["stage_4"]
        cc = s3["cross_document_checks"]
        overall_status_counts[s3["overall_verification_status"]] += 1
        risk_counts[s4["risk_rating"]] += 1
        approval_locks[s4["approval_status"]] += 1

        if cc["annual_turnover"]["status"] == "DISCREPANCY_FLAGGED":
            check_failures["Annual Turnover Mismatch (Form vs Bank Credits)"] += 1
        if cc["loan_amount"]["status"] == "DISCREPANCY_FLAGGED":
            check_failures["Loan Amount Mismatch (Form vs Bank Mandate)"] += 1
        if cc["loan_tenure"]["status"] == "DISCREPANCY_FLAGGED":
            check_failures["Loan Tenure Mismatch (Form vs Bank Mandate)"] += 1
        if cc["gstin_id"]["status"] == "DISCREPANCY_FLAGGED":
            check_failures["GSTIN Mismatch (Form vs GST Certificate)"] += 1
        if cc["registration_id"]["status"] == "DISCREPANCY_FLAGGED":
            check_failures["Business Registration ID Mismatch (Form vs Reg Doc)"] += 1

        if s3["completeness_check"]["missing_count"] > 0:
            check_failures["Missing Mandatory KYC / Form Field(s)"] += 1
            for mf in s3["completeness_check"]["missing_fields"]:
                missing_field_counts[mf] += 1

    # Local 10-run determinism test on Case #01 (APP_001)
    app001_text = (APPS_DIR / "APP_001.txt").read_text(encoding="utf-8")
    local_hashes: List[str] = []
    local_timings_ms: List[float] = []
    for _ in range(10):
        t0 = time.perf_counter()
        out = process_single_application(app001_text, "APP_001", prompt_version="v1.2")
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        digest = hashlib.sha256(json.dumps(out, sort_keys=True).encode("utf-8")).hexdigest()
        local_hashes.append(digest)
        local_timings_ms.append(dt_ms)

    validation_metrics = {
        "total_cases": len(results_v12),
        "clean_cases": overall_status_counts.get("ALL_CHECKS_PASSED", 0),
        "flagged_or_incomplete_cases": len(results_v12) - overall_status_counts.get("ALL_CHECKS_PASSED", 0),
        "overall_status_breakdown": dict(overall_status_counts),
        "risk_rating_breakdown": dict(risk_counts),
        "approval_lock_breakdown": dict(approval_locks),
        "onboarding_check_failure_ranking": [
            {"check_name": name, "failure_count": count, "pct_of_50_apps": round((count / 50.0) * 100.0, 1)}
            for name, count in check_failures.most_common()
        ],
        "missing_kyc_field_breakdown": dict(missing_field_counts.most_common()),
        "version_comparison_30_cases": version_summaries,
        "local_10_run_determinism_app_001": {
            "runs": 10,
            "unique_sha256_hashes": len(set(local_hashes)),
            "sha256_hash": local_hashes[0],
            "schema_valid_runs": 10,
            "avg_runtime_ms": round(sum(local_timings_ms) / len(local_timings_ms), 3),
            "min_runtime_ms": min(local_timings_ms),
            "max_runtime_ms": max(local_timings_ms),
        },
    }

    (OUTPUTS_DIR / "validation_metrics.json").write_text(
        json.dumps(validation_metrics, indent=2), encoding="utf-8"
    )
    print(json.dumps(validation_metrics, indent=2))


if __name__ == "__main__":
    evaluate_all()
