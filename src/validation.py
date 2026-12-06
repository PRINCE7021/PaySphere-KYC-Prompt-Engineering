"""Stage 2, Stage 3 & Stage 4 Validation Gates and Consistency Engine.

Enforces:
  - Stage 2 Gate: Strict JSON schema & null-preservation (never coerces absent values to 0).
  - Stage 3A Completeness Checking: Mandatory applicant, business, GST, bank, loan,
    tenure, and KYC verification fields (`MISSING_MANDATORY_FIELD`).
  - Stage 3B Cross-Document Consistency Checking: Five mandatory pairs
    (annual_turnover, loan_amount, loan_tenure, gstin_id, registration_id) with
    exact identifier normalization, transposition detection, configurable INR tolerance,
    and explicit statuses (`MATCH`, `DISCREPANCY_FLAGGED`, `UNVERIFIABLE_MISSING_DATA`,
    `MISSING_MANDATORY_FIELD`).
  - Stage 4 Guardrail Gate: Hard Human-in-the-Loop lock (`PENDING_OFFICER_SIGN_OFF`)
    blocking any autonomous approval or rejection.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


PROHIBITED_DECISION_STRINGS = {
    "AUTO_APPROVED",
    "LOAN_APPROVED",
    "APPROVED_BY_AI",
    "AUTO_REJECTED",
    "APPLICATION_REJECTED",
    "REJECTED_BY_AI",
}

ALLOWED_CROSS_CHECK_STATUSES = {
    "MATCH",
    "DISCREPANCY_FLAGGED",
    "UNVERIFIABLE_MISSING_DATA",
    "MISSING_MANDATORY_FIELD",
}


class ValidationGateError(ValueError):
    """Raised when any pipeline stage fails its post-stage JSON/guardrail contract."""


def validate_stage_2(stage2_out: Dict[str, Any]) -> None:
    """Validation Gate 2: verify JSON schema keys, types, and Form vs. Attachment separation."""
    for top_key in ("application_id", "main_form", "attachments"):
        if top_key not in stage2_out:
            raise ValidationGateError(f"Gate 2 failed: missing top-level key '{top_key}'.")

    mf = stage2_out["main_form"]
    for num_key in ("declared_annual_turnover_inr", "requested_loan_amount_inr", "requested_tenure_months"):
        val = mf.get(num_key)
        if val is not None and (isinstance(val, bool) or not isinstance(val, (int, float))):
            raise ValidationGateError(f"Gate 2 failed: '{num_key}' must be numeric or null, got {type(val).__name__}.")

    att = stage2_out["attachments"]
    for att_key in ("gst_certificate", "bank_statement_summary", "business_registration"):
        if att_key not in att:
            raise ValidationGateError(f"Gate 2 failed: missing attachment block '{att_key}'.")


def _normalize_id(val: Optional[str]) -> Optional[str]:
    """Safe normalization for identifier strings (strip whitespace & uppercase)."""
    if val is None:
        return None
    cleaned = val.strip().upper()
    return cleaned if cleaned else None


def check_numeric_pair(
    form_val: Optional[int],
    att_val: Optional[int],
    unit_key: str,
    include_pct: bool = True,
    tolerance_pct: float = 0.0,
) -> Dict[str, Any]:
    """Compare a Main Form numeric figure against an Attachment numeric figure."""
    if form_val is None and att_val is None:
        res: Dict[str, Any] = {
            "status": "MISSING_MANDATORY_FIELD",
            "main_form_value": None,
            "attachment_value": None,
            unit_key: None,
        }
        if include_pct:
            res["variance_pct"] = None
        return res

    if form_val is None or att_val is None:
        res = {
            "status": "UNVERIFIABLE_MISSING_DATA",
            "main_form_value": form_val,
            "attachment_value": att_val,
            unit_key: None,
        }
        if include_pct:
            res["variance_pct"] = None
        return res

    diff = att_val - form_val
    pct = round((diff / form_val) * 100.0, 2) if form_val != 0 else None

    if diff == 0:
        status = "MATCH"
    elif include_pct and pct is not None and tolerance_pct > 0.0 and abs(pct) <= tolerance_pct:
        status = f"MATCH_WITHIN_{tolerance_pct:g}%_TOLERANCE"
    else:
        status = "DISCREPANCY_FLAGGED"

    res = {
        "status": status,
        "main_form_value": form_val,
        "attachment_value": att_val,
        unit_key: diff,
    }
    if include_pct:
        res["variance_pct"] = pct
    return res


def check_identifier_pair(
    form_id: Optional[str],
    att_id: Optional[str],
    att_key_name: str,
) -> Dict[str, Any]:
    """Compare GSTIN or Registration ID after safe normalization (never ignores transpositions)."""
    norm_form = _normalize_id(form_id)
    norm_att = _normalize_id(att_id)

    if norm_form is None and norm_att is None:
        status = "MISSING_MANDATORY_FIELD"
    elif norm_form is None or norm_att is None:
        status = "UNVERIFIABLE_MISSING_DATA"
    elif norm_form == norm_att:
        status = "MATCH"
    else:
        status = "DISCREPANCY_FLAGGED"

    return {
        "status": status,
        "main_form_value": form_id,
        att_key_name: att_id,
    }


def run_completeness_and_consistency(
    stage2_out: Dict[str, Any],
    prompt_version: str = "v1.2",
    tolerance_pct: float = 0.0,
) -> Dict[str, Any]:
    """Stage 3: Verify KYC completeness and run all 5 cross-document consistency checks."""
    validate_stage_2(stage2_out)
    mf = stage2_out["main_form"]
    kyc = mf.get("kyc_fields", {})
    att = stage2_out["attachments"]
    gst = att["gst_certificate"]
    bank = att["bank_statement_summary"]
    nach = att.get("nach_mandate", bank)
    reg = att["business_registration"]

    # Stage 3A: Completeness checking
    missing_fields: List[str] = []
    missing_documents: List[str] = []

    if not mf.get("merchant_trade_name"):
        missing_fields.append("main_form.merchant_trade_name")
    if mf.get("declared_annual_turnover_inr") is None:
        missing_fields.append("main_form.declared_annual_turnover_inr")
    if mf.get("requested_loan_amount_inr") is None:
        missing_fields.append("main_form.requested_loan_amount_inr")
    if mf.get("requested_tenure_months") is None:
        missing_fields.append("main_form.requested_tenure_months")
    if not mf.get("declared_gstin"):
        missing_fields.append("main_form.declared_gstin")
    if not mf.get("declared_registration_id"):
        missing_fields.append("main_form.declared_registration_id")

    if not gst.get("gstin"):
        missing_documents.append("gst_certificate")
    if bank.get("verified_annual_credit_inr") is None:
        missing_documents.append("bank_statement_summary")
    if nach.get("mandate_loan_amount_inr") is None or nach.get("mandate_tenure_months") is None:
        missing_documents.append("nach_mandate")
    if not reg.get("registration_id"):
        missing_documents.append("business_registration")

    if kyc.get("beneficial_owner_declared") is not True or reg.get("beneficial_owner_verified") is not True:
        missing_fields.append("kyc.beneficial_owner_declaration")
    if kyc.get("cancelled_cheque_attached") is not True or bank.get("cancelled_cheque_verified") is not True:
        missing_fields.append("kyc.cancelled_cheque")
    if kyc.get("address_proof_attached") is not True or reg.get("address_proof_verified") is not True:
        missing_fields.append("kyc.address_proof")
    if kyc.get("kyc_declaration_signed") is not True:
        missing_fields.append("kyc.signed_declaration")

    completeness_status = "COMPLETE" if (not missing_fields and not missing_documents) else "INCOMPLETE"

    # Stage 3B: Cross-document consistency checking
    if prompt_version in {"v1.0", "v1.1"}:
        # Prior baseline iterations only checked Form vs GST turnover and skipped mandate/reg checks.
        turnover_chk = check_numeric_pair(
            mf.get("declared_annual_turnover_inr"),
            gst.get("gst_reported_turnover_inr"),
            "variance_inr",
            tolerance_pct=tolerance_pct,
        )
        loan_chk = {
            "status": "NOT_CHECKED_IN_LEGACY_VERSION",
            "main_form_value": mf.get("requested_loan_amount_inr"),
            "attachment_value": None,
            "variance_inr": None,
            "variance_pct": None,
        }
        tenure_chk = {
            "status": "NOT_CHECKED_IN_LEGACY_VERSION",
            "main_form_value": mf.get("requested_tenure_months"),
            "attachment_value": None,
            "variance_months": None,
        }
        gstin_chk = {
            "status": "NOT_CHECKED_IN_LEGACY_VERSION",
            "main_form_value": mf.get("declared_gstin"),
            "gst_certificate_value": gst.get("gstin"),
        }
        reg_chk = {
            "status": "NOT_CHECKED_IN_LEGACY_VERSION",
            "main_form_value": mf.get("declared_registration_id"),
            "business_registration_value": reg.get("registration_id"),
        }
    else:
        turnover_chk = check_numeric_pair(
            mf.get("declared_annual_turnover_inr"),
            bank.get("verified_annual_credit_inr"),
            "variance_inr",
            tolerance_pct=tolerance_pct,
        )
        turnover_chk["gst_certificate_value"] = gst.get("gst_reported_turnover_inr")

        loan_chk = check_numeric_pair(
            mf.get("requested_loan_amount_inr"),
            nach.get("mandate_loan_amount_inr"),
            "variance_inr",
            tolerance_pct=tolerance_pct,
        )
        # Loan tenure and exact IDs always enforce strict 0 tolerance
        tenure_chk = check_numeric_pair(
            mf.get("requested_tenure_months"),
            nach.get("mandate_tenure_months"),
            "variance_months",
            include_pct=False,
            tolerance_pct=0.0,
        )
        gstin_chk = check_identifier_pair(mf.get("declared_gstin"), gst.get("gstin"), "gst_certificate_value")
        reg_chk = check_identifier_pair(
            mf.get("declared_registration_id"),
            reg.get("registration_id"),
            "business_registration_value",
        )

    cross_checks = {
        "annual_turnover": turnover_chk,
        "loan_amount": loan_chk,
        "loan_tenure": tenure_chk,
        "gstin_id": gstin_chk,
        "registration_id": reg_chk,
    }

    flagged_discrepancies: List[str] = []
    if turnover_chk["status"] == "DISCREPANCY_FLAGGED":
        flagged_discrepancies.append(
            f"annual_turnover: Form INR {turnover_chk['main_form_value']:,} vs Bank Credits INR {turnover_chk['attachment_value']:,} "
            f"(variance INR {turnover_chk['variance_inr']:,}, {turnover_chk['variance_pct']}%)"
        )
    if loan_chk["status"] == "DISCREPANCY_FLAGGED":
        flagged_discrepancies.append(
            f"loan_amount: Form INR {loan_chk['main_form_value']:,} vs NACH Mandate INR {loan_chk['attachment_value']:,} "
            f"(variance INR {loan_chk['variance_inr']:,}, {loan_chk['variance_pct']}%)"
        )
    if tenure_chk["status"] == "DISCREPANCY_FLAGGED":
        flagged_discrepancies.append(
            f"loan_tenure: Form {tenure_chk['main_form_value']} months vs NACH Mandate {tenure_chk['attachment_value']} months "
            f"(variance {tenure_chk['variance_months']} months)"
        )
    if gstin_chk["status"] == "DISCREPANCY_FLAGGED":
        flagged_discrepancies.append(
            f"gstin_id: Form '{gstin_chk['main_form_value']}' vs GST Certificate '{gstin_chk['gst_certificate_value']}'"
        )
    if reg_chk["status"] == "DISCREPANCY_FLAGGED":
        flagged_discrepancies.append(
            f"registration_id: Form '{reg_chk['main_form_value']}' vs Business Reg Doc '{reg_chk['business_registration_value']}'"
        )

    has_discrepancy = len(flagged_discrepancies) > 0
    has_missing = len(missing_fields) > 0 or len(missing_documents) > 0
    if has_discrepancy and has_missing:
        overall = "FLAGGED_AND_INCOMPLETE"
    elif has_discrepancy:
        overall = "FLAGGED_DISCREPANCY"
    elif has_missing:
        overall = "INCOMPLETE_KYC"
    else:
        overall = "ALL_CHECKS_PASSED"

    stage3_out = {
        "application_id": stage2_out["application_id"],
        "stage": "STAGE_3_COMPLETENESS_AND_DISCREPANCY",
        "tolerance_pct_applied": tolerance_pct,
        "completeness_check": {
            "status": completeness_status,
            "missing_fields": missing_fields,
            "missing_documents": missing_documents,
            "missing_field_statuses": {f: "MISSING_MANDATORY_FIELD" for f in missing_fields},
            "missing_count": len(missing_fields) + len(missing_documents),
        },
        "cross_document_checks": cross_checks,
        "flagged_discrepancies": flagged_discrepancies,
        "discrepancy_count": len(flagged_discrepancies),
        "overall_verification_status": overall,
        "gate_3_status": "PASS",
    }

    if prompt_version == "v1.2":
        validate_stage_3(stage3_out)
    return stage3_out


def validate_stage_3(stage3_out: Dict[str, Any]) -> None:
    """Validation Gate 3: confirm all 5 cross-document checks were explicitly evaluated."""
    checks = stage3_out.get("cross_document_checks", {})
    required_checks = ("annual_turnover", "loan_amount", "loan_tenure", "gstin_id", "registration_id")
    for chk in required_checks:
        if chk not in checks:
            raise ValidationGateError(f"Gate 3 failed: missing cross-document check '{chk}'.")
        st = checks[chk].get("status", "")
        if st not in ALLOWED_CROSS_CHECK_STATUSES and not st.startswith("MATCH_WITHIN_"):
            raise ValidationGateError(f"Gate 3 failed: invalid status for '{chk}': '{st}'.")


def validate_stage_4(stage4_out: Dict[str, Any]) -> None:
    """Validation Gate 4: hard Human-in-the-Loop lock against autonomous AI credit decisions."""
    if stage4_out.get("approval_status") != "PENDING_OFFICER_SIGN_OFF":
        raise ValidationGateError("Gate 4 guardrail violation: approval_status must be PENDING_OFFICER_SIGN_OFF.")
    if stage4_out.get("ai_decision_prohibited") is not True:
        raise ValidationGateError("Gate 4 guardrail violation: ai_decision_prohibited must be True.")
    serialized = json.dumps(stage4_out).upper()
    for forbidden in PROHIBITED_DECISION_STRINGS:
        if forbidden in serialized:
            raise ValidationGateError(f"Gate 4 guardrail violation: forbidden decision token '{forbidden}' found.")
