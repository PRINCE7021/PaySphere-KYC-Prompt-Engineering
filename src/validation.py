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

ALLOWED_SOURCE_DOCUMENTS = {
    "MAIN_APPLICATION_FORM",
    "GST_CERTIFICATE",
    "BANK_STATEMENT_SUMMARY",
    "NACH_MANDATE",
    "BUSINESS_REGISTRATION_DOCUMENT",
}

ALLOWED_EXTRACTION_STATUSES = {"EXTRACTED", "MISSING", "UNVERIFIABLE"}

CANONICAL_STAGE2_FIELDS = (
    "main_form.merchant_trade_name",
    "main_form.city",
    "main_form.locality",
    "main_form.business_category",
    "main_form.declared_annual_turnover_inr",
    "main_form.requested_loan_amount_inr",
    "main_form.requested_tenure_months",
    "main_form.declared_gstin",
    "main_form.declared_registration_id",
    "main_form.kyc_fields.beneficial_owner_declared",
    "main_form.kyc_fields.cancelled_cheque_attached",
    "main_form.kyc_fields.address_proof_attached",
    "main_form.kyc_fields.kyc_declaration_signed",
    "gst_certificate.gstin",
    "gst_certificate.gst_reported_turnover_inr",
    "gst_certificate.gst_status",
    "bank_statement_summary.bank_reference",
    "bank_statement_summary.verified_annual_credit_inr",
    "bank_statement_summary.cancelled_cheque_verified",
    "nach_mandate.mandate_loan_amount_inr",
    "nach_mandate.mandate_tenure_months",
    "business_registration.registration_id",
    "business_registration.entity_type",
    "business_registration.registered_city",
    "business_registration.address_proof_verified",
    "business_registration.beneficial_owner_verified",
)


class ValidationGateError(ValueError):
    """Raised when any pipeline stage fails its post-stage JSON/guardrail contract."""


def _is_num_or_none(val: Any) -> bool:
    return val is None or (not isinstance(val, bool) and isinstance(val, (int, float)))


def _is_nonempty_str_or_none(val: Any) -> bool:
    return val is None or (isinstance(val, str) and bool(val.strip()))


def _is_bool_or_none(val: Any) -> bool:
    return val is None or isinstance(val, bool)


def validate_stage_2(stage2_out: Dict[str, Any]) -> None:
    """Validation Gate 2: enforce strict JSON schema, types, Form/Attachment split & provenance."""
    if not isinstance(stage2_out, dict):
        raise ValidationGateError("Gate 2 failed: Stage 2 output must be a JSON object.")

    for top_key in ("application_id", "main_form", "attachments", "extracted_fields"):
        if top_key not in stage2_out:
            raise ValidationGateError(f"Gate 2 failed: missing top-level key '{top_key}'.")

    app_id = stage2_out.get("application_id")
    if not isinstance(app_id, str) or not app_id.strip():
        raise ValidationGateError("Gate 2 failed: 'application_id' must be a non-empty string.")

    mf = stage2_out["main_form"]
    if not isinstance(mf, dict):
        raise ValidationGateError("Gate 2 failed: 'main_form' must be an object.")

    required_mf_str = (
        "merchant_trade_name",
        "city",
        "locality",
        "business_category",
        "declared_gstin",
        "declared_registration_id",
    )
    for k in required_mf_str:
        if k not in mf:
            raise ValidationGateError(f"Gate 2 failed: missing main_form.{k}.")
        if not _is_nonempty_str_or_none(mf[k]):
            raise ValidationGateError(f"Gate 2 failed: main_form.{k} must be non-empty string or null.")

    required_mf_num = ("declared_annual_turnover_inr", "requested_loan_amount_inr", "requested_tenure_months")
    for k in required_mf_num:
        if k not in mf:
            raise ValidationGateError(f"Gate 2 failed: missing main_form.{k}.")
        if not _is_num_or_none(mf[k]):
            raise ValidationGateError(
                f"Gate 2 failed: main_form.{k} must be numeric or null, got {type(mf[k]).__name__}."
            )

    kyc = mf.get("kyc_fields")
    if not isinstance(kyc, dict):
        raise ValidationGateError("Gate 2 failed: main_form.kyc_fields must be an object.")
    for k in (
        "beneficial_owner_declared",
        "cancelled_cheque_attached",
        "address_proof_attached",
        "kyc_declaration_signed",
    ):
        if k not in kyc:
            raise ValidationGateError(f"Gate 2 failed: missing main_form.kyc_fields.{k}.")
        if not _is_bool_or_none(kyc[k]):
            raise ValidationGateError(f"Gate 2 failed: main_form.kyc_fields.{k} must be bool or null.")

    att = stage2_out["attachments"]
    if not isinstance(att, dict):
        raise ValidationGateError("Gate 2 failed: 'attachments' must be an object.")
    for att_key in ("gst_certificate", "bank_statement_summary", "nach_mandate", "business_registration"):
        if not isinstance(att.get(att_key), dict):
            raise ValidationGateError(f"Gate 2 failed: missing or invalid attachment block '{att_key}'.")

    gst = att["gst_certificate"]
    for k in ("gstin", "gst_status"):
        if k not in gst or not _is_nonempty_str_or_none(gst[k]):
            raise ValidationGateError(f"Gate 2 failed: gst_certificate.{k} missing or invalid.")
    if "gst_reported_turnover_inr" not in gst or not _is_num_or_none(gst["gst_reported_turnover_inr"]):
        raise ValidationGateError("Gate 2 failed: gst_certificate.gst_reported_turnover_inr must be numeric or null.")

    bank = att["bank_statement_summary"]
    if "bank_reference" not in bank or not _is_nonempty_str_or_none(bank["bank_reference"]):
        raise ValidationGateError("Gate 2 failed: bank_statement_summary.bank_reference missing or invalid.")
    if "verified_annual_credit_inr" not in bank or not _is_num_or_none(bank["verified_annual_credit_inr"]):
        raise ValidationGateError("Gate 2 failed: bank_statement_summary.verified_annual_credit_inr must be numeric or null.")
    if "cancelled_cheque_verified" not in bank or not _is_bool_or_none(bank["cancelled_cheque_verified"]):
        raise ValidationGateError("Gate 2 failed: bank_statement_summary.cancelled_cheque_verified must be bool or null.")

    nach = att["nach_mandate"]
    for k in ("mandate_loan_amount_inr", "mandate_tenure_months"):
        if k not in nach or not _is_num_or_none(nach[k]):
            raise ValidationGateError(f"Gate 2 failed: nach_mandate.{k} must be numeric or null.")

    reg = att["business_registration"]
    for k in ("registration_id", "entity_type", "registered_city"):
        if k not in reg or not _is_nonempty_str_or_none(reg[k]):
            raise ValidationGateError(f"Gate 2 failed: business_registration.{k} missing or invalid.")
    for k in ("address_proof_verified", "beneficial_owner_verified"):
        if k not in reg or not _is_bool_or_none(reg[k]):
            raise ValidationGateError(f"Gate 2 failed: business_registration.{k} must be bool or null.")

    provenance = stage2_out.get("extracted_fields")
    if not isinstance(provenance, list) or not provenance:
        raise ValidationGateError("Gate 2 failed: 'extracted_fields' must be a non-empty provenance list.")

    seen_fields: set[str] = set()
    for idx, entry in enumerate(provenance):
        if not isinstance(entry, dict):
            raise ValidationGateError(f"Gate 2 failed: extracted_fields[{idx}] must be an object.")
        for req_k in ("field_name", "value", "source_document", "source_evidence", "extraction_status", "confidence"):
            if req_k not in entry:
                raise ValidationGateError(
                    f"Gate 2 failed: extracted_fields[{idx}] missing provenance key '{req_k}'."
                )
        fname = entry["field_name"]
        if not isinstance(fname, str) or not fname.strip():
            raise ValidationGateError(f"Gate 2 failed: extracted_fields[{idx}].field_name must be non-empty string.")
        sdoc = entry["source_document"]
        if sdoc not in ALLOWED_SOURCE_DOCUMENTS:
            raise ValidationGateError(f"Gate 2 failed: invalid source_document '{sdoc}' for '{fname}'.")
        sevid = entry["source_evidence"]
        if not isinstance(sevid, str) or not sevid.strip():
            raise ValidationGateError(f"Gate 2 failed: missing/empty source_evidence for '{fname}'.")
        estatus = entry["extraction_status"]
        if estatus not in ALLOWED_EXTRACTION_STATUSES:
            raise ValidationGateError(f"Gate 2 failed: invalid extraction_status '{estatus}' for '{fname}'.")
        conf = entry["confidence"]
        if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
            raise ValidationGateError(
                f"Gate 2 failed: confidence for '{fname}' must be a float in [0.0, 1.0], got {conf!r}."
            )
        if fname in seen_fields:
            raise ValidationGateError(f"Gate 2 failed: duplicate provenance entry for '{fname}'.")
        seen_fields.add(fname)

    missing_prov = [f for f in CANONICAL_STAGE2_FIELDS if f not in seen_fields]
    if missing_prov:
        raise ValidationGateError(
            f"Gate 2 failed: missing provenance entries for required Stage 2 field(s): {missing_prov}"
        )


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
