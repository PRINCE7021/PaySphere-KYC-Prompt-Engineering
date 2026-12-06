"""PaySphere 4-Stage KYC & Loan Document Summary Pipeline (Case Study No. 67 - Variant B).

Processes raw merchant onboarding application packets (.txt) through four chained
stages with strict JSON interface contracts and validation gates after every stage:
  Stage 1: Anonymised input ingestion & PII scrubbing verification
  Stage 2: Structured JSON fact extraction (Main Form vs. Supporting Attachments)
  Stage 3: Completeness check & cross-document figure discrepancy flagging
  Stage 4: Officer-ready summary note generation with hard Human-in-the-Loop lock
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BASE_DIR = Path(__file__).resolve().parent.parent
APPS_DIR = BASE_DIR / "data" / "synthetic_applications"
OUTPUTS_DIR = BASE_DIR / "outputs"
NOTES_DIR = OUTPUTS_DIR / "officer_notes"

PROHIBITED_DECISION_STRINGS = {
    "AUTO_APPROVED",
    "LOAN_APPROVED",
    "APPROVED_BY_AI",
    "AUTO_REJECTED",
    "APPLICATION_REJECTED",
    "REJECTED_BY_AI",
}


class ValidationGateError(ValueError):
    """Raised when any pipeline stage fails its post-stage JSON/guardrail contract."""


# ---------------------------------------------------------------------------
# Stage 1: Anonymised Input Ingestion & PII Scrubbing Verification
# ---------------------------------------------------------------------------

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"(?:\+91[-\s]?)?\d{5}[-\s]?\d{5}")
PAN_PATTERN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR_PATTERN = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")


def run_stage_1(raw_text: str, application_id: str) -> Dict[str, Any]:
    """Scrub personal identifiers from raw text and verify section structure."""
    alias_match = re.search(r"Synthetic Merchant Alias\s*:\s*(.+)", raw_text)
    merchant_alias = alias_match.group(1).strip() if alias_match else f"SYNTH-{application_id}"

    redactions = {
        "owner_names_redacted": 0,
        "emails_redacted": 0,
        "phones_redacted": 0,
        "tax_refs_redacted": 0,
    }

    scrubbed_lines: List[str] = []
    for line in raw_text.splitlines():
        if line.startswith("Applicant Contact Name"):
            line = "Applicant Contact Name   : [REDACTED_APPLICANT_NAME]"
            redactions["owner_names_redacted"] += 1
        elif line.startswith("Applicant Email"):
            line = "Applicant Email          : [REDACTED_EMAIL]"
            redactions["emails_redacted"] += 1
        elif line.startswith("Applicant Phone"):
            line = "Applicant Phone          : [REDACTED_PHONE]"
            redactions["phones_redacted"] += 1
        elif line.startswith("Applicant Tax Ref"):
            line = "Applicant Tax Ref (Mask) : [REDACTED_TAX_REF]"
            redactions["tax_refs_redacted"] += 1
        else:
            line, email_n = EMAIL_PATTERN.subn("[REDACTED_EMAIL]", line)
            line, phone_n = PHONE_PATTERN.subn("[REDACTED_PHONE]", line)
            line, pan_n = PAN_PATTERN.subn("[REDACTED_PAN]", line)
            line, aadhaar_n = AADHAAR_PATTERN.subn("[REDACTED_AADHAAR]", line)
            redactions["emails_redacted"] += email_n
            redactions["phones_redacted"] += phone_n
            redactions["tax_refs_redacted"] += pan_n + aadhaar_n
        scrubbed_lines.append(line)

    sanitized_text = "\n".join(scrubbed_lines) + "\n"

    expected_sections = [
        ("MAIN_APPLICATION_FORM", "[SECTION 1: MAIN APPLICATION FORM]"),
        ("GST_CERTIFICATE", "[SECTION 2: ATTACHMENT — GST CERTIFICATE]"),
        ("BANK_STATEMENT_SUMMARY", "[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]"),
        ("BUSINESS_REGISTRATION_DOCUMENT", "[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]"),
    ]
    sections_detected = [name for name, marker in expected_sections if marker in sanitized_text]

    stage1_out = {
        "application_id": application_id,
        "stage": "STAGE_1_INGESTION_AND_PII_SCRUB",
        "merchant_alias": merchant_alias,
        "scrubbing_verified": True,
        "redactions_applied": redactions,
        "sections_detected": sections_detected,
        "sanitized_document_text": sanitized_text,
        "gate_1_status": "PASS",
    }
    validate_stage_1(stage1_out)
    return stage1_out


def validate_stage_1(stage1_out: Dict[str, Any]) -> None:
    """Validation Gate 1: confirm zero residual raw PII and required structure."""
    text = stage1_out.get("sanitized_document_text", "")
    if not stage1_out.get("scrubbing_verified"):
        raise ValidationGateError("Gate 1 failed: scrubbing_verified is False.")
    if (
        EMAIL_PATTERN.search(text)
        or PHONE_PATTERN.search(text)
        or PAN_PATTERN.search(text)
        or AADHAAR_PATTERN.search(text)
    ):
        raise ValidationGateError("Gate 1 failed: unredacted PII pattern detected after scrubbing.")
    if len(stage1_out.get("sections_detected", [])) < 4:
        raise ValidationGateError("Gate 1 failed: missing one or more required packet sections.")


# ---------------------------------------------------------------------------
# Stage 2: Structured JSON Fact Extraction (Main Form vs. Attachments)
# ---------------------------------------------------------------------------

def _split_sections(sanitized_text: str) -> Dict[str, str]:
    """Split sanitized text into its four logical document sections."""
    markers = {
        "main_form": "[SECTION 1: MAIN APPLICATION FORM]",
        "gst_certificate": "[SECTION 2: ATTACHMENT — GST CERTIFICATE]",
        "bank_statement": "[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]",
        "business_registration": "[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]",
    }
    positions: List[Tuple[int, str]] = []
    for key, marker in markers.items():
        pos = sanitized_text.find(marker)
        if pos != -1:
            positions.append((pos, key))
    positions.sort()

    sections: Dict[str, str] = {}
    for i, (start_pos, key) in enumerate(positions):
        end_pos = positions[i + 1][0] if i + 1 < len(positions) else len(sanitized_text)
        sections[key] = sanitized_text[start_pos:end_pos]
    return sections


def _extract_field(section_text: str, label: str) -> Optional[str]:
    """Extract string value for `Label : Value` in a section, or None if missing."""
    pattern = re.compile(rf"^{re.escape(label)}\s*:\s*(.+)$", re.MULTILINE)
    match = pattern.search(section_text)
    if not match:
        return None
    val = match.group(1).strip()
    if val in {"", "[NOT PROVIDED]", "N/A", "NONE", "null"}:
        return None
    return val


def _parse_inr(raw_val: Optional[str], coerce_missing_zero: bool = False) -> Optional[int]:
    """Parse `INR 10,400,000` into an integer or None (or 0 in v1.0 baseline mode)."""
    if raw_val is None:
        return 0 if coerce_missing_zero else None
    digits = re.sub(r"[^\d]", "", raw_val)
    if not digits:
        return 0 if coerce_missing_zero else None
    return int(digits)


def _parse_months(raw_val: Optional[str], coerce_missing_zero: bool = False) -> Optional[int]:
    """Parse `24 months` into an integer or None (or 0 in v1.0 baseline mode)."""
    if raw_val is None:
        return 0 if coerce_missing_zero else None
    match = re.search(r"\d+", raw_val)
    if not match:
        return 0 if coerce_missing_zero else None
    return int(match.group(0))


def _parse_bool(raw_val: Optional[str]) -> Optional[bool]:
    """Parse YES/NO into boolean or None."""
    if raw_val is None:
        return None
    upper = raw_val.upper()
    if upper in {"YES", "TRUE", "VERIFIED"}:
        return True
    if upper in {"NO", "FALSE", "MISSING"}:
        return False
    return None


def run_stage_2(stage1_out: Dict[str, Any], prompt_version: str = "v1.2") -> Dict[str, Any]:
    """Extract structured Main Form and Attachment JSON facts from sanitized text."""
    sections = _split_sections(stage1_out["sanitized_document_text"])
    mf_txt = sections.get("main_form", "")
    gst_txt = sections.get("gst_certificate", "")
    bank_txt = sections.get("bank_statement", "")
    reg_txt = sections.get("business_registration", "")

    # v1.0 baseline intentionally demonstrates the negative-constraint bug:
    # coercing absent numeric fields to 0 instead of preserving null.
    coerce_zero = prompt_version == "v1.0"

    loc_raw = _extract_field(mf_txt, "Business Locality") or ""
    locality = loc_raw.split(",")[0].strip() if "," in loc_raw else (loc_raw or None)

    notes: List[str] = []
    form_turnover = _parse_inr(_extract_field(mf_txt, "Declared Annual Turnover"), coerce_zero)
    form_tenure = _parse_months(_extract_field(mf_txt, "Requested Loan Tenure"), coerce_zero)

    if coerce_zero:
        if _extract_field(mf_txt, "Declared Annual Turnover") is None:
            notes.append("v1.0_baseline_coerced_missing_turnover_to_0")
        if _extract_field(mf_txt, "Requested Loan Tenure") is None:
            notes.append("v1.0_baseline_coerced_missing_tenure_to_0")

    stage2_out = {
        "application_id": stage1_out["application_id"],
        "stage": "STAGE_2_FACT_EXTRACTION",
        "prompt_version": prompt_version,
        "main_form": {
            "merchant_trade_name": _extract_field(mf_txt, "Merchant Trade Name"),
            "city": "Bengaluru",
            "locality": locality,
            "business_category": _extract_field(mf_txt, "Business Category"),
            "declared_annual_turnover_inr": form_turnover,
            "requested_loan_amount_inr": _parse_inr(_extract_field(mf_txt, "Requested Loan Amount"), coerce_zero),
            "requested_tenure_months": form_tenure,
            "declared_gstin": _extract_field(mf_txt, "Declared GSTIN"),
            "declared_registration_id": _extract_field(mf_txt, "Declared Registration ID"),
            "kyc_fields": {
                "beneficial_owner_declared": _parse_bool(_extract_field(mf_txt, "Beneficial Owner Declared")),
                "cancelled_cheque_attached": _parse_bool(_extract_field(mf_txt, "Cancelled Cheque Attached")),
                "address_proof_attached": _parse_bool(_extract_field(mf_txt, "Address Proof Attached")),
                "kyc_declaration_signed": _parse_bool(_extract_field(mf_txt, "KYC Declaration Signed")),
            },
        },
        "attachments": {
            "gst_certificate": {
                "gstin": _extract_field(gst_txt, "Certificate GSTIN"),
                "gst_reported_turnover_inr": _parse_inr(_extract_field(gst_txt, "GST Reported Turnover"), coerce_zero),
                "gst_status": _extract_field(gst_txt, "Registration Status"),
            },
            "bank_statement_summary": {
                "verified_annual_credit_inr": _parse_inr(_extract_field(bank_txt, "12M Verified Credits"), coerce_zero),
                "mandate_loan_amount_inr": _parse_inr(_extract_field(bank_txt, "Mandate Loan Amount"), coerce_zero),
                "mandate_tenure_months": _parse_months(_extract_field(bank_txt, "Mandate Loan Tenure"), coerce_zero),
                "cancelled_cheque_verified": _parse_bool(_extract_field(bank_txt, "Cancelled Cheque Verified")),
            },
            "business_registration": {
                "registration_id": _extract_field(reg_txt, "Registration ID"),
                "entity_type": _extract_field(reg_txt, "Entity Type"),
                "registered_city": "Bengaluru",
                "address_proof_verified": _parse_bool(_extract_field(reg_txt, "Address Proof Verified")),
                "beneficial_owner_verified": _parse_bool(_extract_field(reg_txt, "Beneficial Owner Verified")),
            },
        },
        "extraction_notes": notes,
        "gate_2_status": "PASS",
    }
    validate_stage_2(stage2_out)
    return stage2_out


def validate_stage_2(stage2_out: Dict[str, Any]) -> None:
    """Validation Gate 2: verify JSON contract types and separate Form/Attachment keys."""
    for top_key in ("application_id", "main_form", "attachments"):
        if top_key not in stage2_out:
            raise ValidationGateError(f"Gate 2 failed: missing top-level key {top_key}.")

    mf = stage2_out["main_form"]
    for num_key in ("declared_annual_turnover_inr", "requested_loan_amount_inr", "requested_tenure_months"):
        val = mf.get(num_key)
        if val is not None and not isinstance(val, (int, float)):
            raise ValidationGateError(f"Gate 2 failed: {num_key} must be numeric or null.")

    att = stage2_out["attachments"]
    for att_key in ("gst_certificate", "bank_statement_summary", "business_registration"):
        if att_key not in att:
            raise ValidationGateError(f"Gate 2 failed: missing attachment block {att_key}.")


# ---------------------------------------------------------------------------
# Stage 3: Completeness Check & Cross-Document Discrepancy Flagging
# ---------------------------------------------------------------------------

def _check_numeric_pair(
    form_val: Optional[int],
    att_val: Optional[int],
    unit_key: str,
    include_pct: bool = True,
) -> Dict[str, Any]:
    """Compare a Main Form numeric figure against an Attachment numeric figure."""
    if form_val is None or att_val is None:
        res: Dict[str, Any] = {
            "status": "UNVERIFIABLE_MISSING_DATA",
            "main_form_value": form_val,
            "attachment_value": att_val,
            unit_key: None,
        }
        if include_pct:
            res["variance_pct"] = None
        return res

    diff = att_val - form_val
    status = "MATCH" if diff == 0 else "DISCREPANCY_FLAGGED"
    res = {
        "status": status,
        "main_form_value": form_val,
        "attachment_value": att_val,
        unit_key: diff,
    }
    if include_pct:
        res["variance_pct"] = round((diff / form_val) * 100.0, 2) if form_val != 0 else None
    return res


def run_stage_3(stage2_out: Dict[str, Any], prompt_version: str = "v1.2") -> Dict[str, Any]:
    """Verify KYC completeness and compare Main Form vs. Attachment figures."""
    mf = stage2_out["main_form"]
    kyc = mf["kyc_fields"]
    gst = stage2_out["attachments"]["gst_certificate"]
    bank = stage2_out["attachments"]["bank_statement_summary"]
    reg = stage2_out["attachments"]["business_registration"]

    # 1. Mandatory KYC completeness check
    missing_fields: List[str] = []
    if mf["declared_annual_turnover_inr"] is None:
        missing_fields.append("main_form.declared_annual_turnover_inr")
    if mf["requested_loan_amount_inr"] is None:
        missing_fields.append("main_form.requested_loan_amount_inr")
    if mf["requested_tenure_months"] is None:
        missing_fields.append("main_form.requested_tenure_months")
    if not mf["declared_gstin"]:
        missing_fields.append("main_form.declared_gstin")
    if not mf["declared_registration_id"]:
        missing_fields.append("main_form.declared_registration_id")

    if kyc.get("beneficial_owner_declared") is not True or reg.get("beneficial_owner_verified") is not True:
        missing_fields.append("kyc.beneficial_owner_declaration")
    if kyc.get("cancelled_cheque_attached") is not True or bank.get("cancelled_cheque_verified") is not True:
        missing_fields.append("kyc.cancelled_cheque")
    if kyc.get("address_proof_attached") is not True or reg.get("address_proof_verified") is not True:
        missing_fields.append("kyc.address_proof")
    if kyc.get("kyc_declaration_signed") is not True:
        missing_fields.append("kyc.signed_declaration")

    completeness_status = "COMPLETE" if not missing_fields else "INCOMPLETE"

    # 2. Cross-document figure comparison
    if prompt_version in {"v1.0", "v1.1"}:
        # Prior versions lacked systematic cross-document attachment comparison
        # (only compared turnover against GST or skipped mandate/reg ID checks).
        turnover_chk = _check_numeric_pair(
            mf["declared_annual_turnover_inr"],
            gst["gst_reported_turnover_inr"],
            "variance_inr",
        )
        loan_chk = {"status": "NOT_CHECKED_IN_LEGACY_VERSION", "main_form_value": mf["requested_loan_amount_inr"], "attachment_value": None, "variance_inr": None, "variance_pct": None}
        tenure_chk = {"status": "NOT_CHECKED_IN_LEGACY_VERSION", "main_form_value": mf["requested_tenure_months"], "attachment_value": None, "variance_months": None}
        gstin_chk = {"status": "NOT_CHECKED_IN_LEGACY_VERSION", "main_form_value": mf["declared_gstin"], "gst_certificate_value": gst["gstin"]}
        reg_chk = {"status": "NOT_CHECKED_IN_LEGACY_VERSION", "main_form_value": mf["declared_registration_id"], "business_registration_value": reg["registration_id"]}
    else:
        turnover_chk = _check_numeric_pair(
            mf["declared_annual_turnover_inr"],
            bank["verified_annual_credit_inr"],
            "variance_inr",
        )
        turnover_chk["gst_certificate_value"] = gst["gst_reported_turnover_inr"]

        loan_chk = _check_numeric_pair(
            mf["requested_loan_amount_inr"],
            bank["mandate_loan_amount_inr"],
            "variance_inr",
        )
        tenure_chk = _check_numeric_pair(
            mf["requested_tenure_months"],
            bank["mandate_tenure_months"],
            "variance_months",
            include_pct=False,
        )

        if not mf["declared_gstin"] or not gst["gstin"]:
            gstin_status = "UNVERIFIABLE_MISSING_DATA"
        elif mf["declared_gstin"] == gst["gstin"]:
            gstin_status = "MATCH"
        else:
            gstin_status = "DISCREPANCY_FLAGGED"
        gstin_chk = {
            "status": gstin_status,
            "main_form_value": mf["declared_gstin"],
            "gst_certificate_value": gst["gstin"],
        }

        if not mf["declared_registration_id"] or not reg["registration_id"]:
            reg_status = "UNVERIFIABLE_MISSING_DATA"
        elif mf["declared_registration_id"] == reg["registration_id"]:
            reg_status = "MATCH"
        else:
            reg_status = "DISCREPANCY_FLAGGED"
        reg_chk = {
            "status": reg_status,
            "main_form_value": mf["declared_registration_id"],
            "business_registration_value": reg["registration_id"],
        }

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
            f"loan_amount: Form INR {loan_chk['main_form_value']:,} vs Bank Mandate INR {loan_chk['attachment_value']:,} "
            f"(variance INR {loan_chk['variance_inr']:,}, {loan_chk['variance_pct']}%)"
        )
    if tenure_chk["status"] == "DISCREPANCY_FLAGGED":
        flagged_discrepancies.append(
            f"loan_tenure: Form {tenure_chk['main_form_value']} months vs Bank Mandate {tenure_chk['attachment_value']} months "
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
    has_missing = len(missing_fields) > 0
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
        "completeness_check": {
            "status": completeness_status,
            "missing_fields": missing_fields,
            "missing_count": len(missing_fields),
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
    valid_statuses = {"MATCH", "DISCREPANCY_FLAGGED", "UNVERIFIABLE_MISSING_DATA"}
    for chk in required_checks:
        if chk not in checks:
            raise ValidationGateError(f"Gate 3 failed: missing cross-document check {chk}.")
        if checks[chk].get("status") not in valid_statuses:
            raise ValidationGateError(f"Gate 3 failed: invalid status for {chk}: {checks[chk].get('status')}.")


# ---------------------------------------------------------------------------
# Stage 4: Officer-Ready Summary Note & Hard Human-in-the-Loop Approval Lock
# ---------------------------------------------------------------------------

def run_stage_4(
    stage1_out: Dict[str, Any],
    stage2_out: Dict[str, Any],
    stage3_out: Dict[str, Any],
) -> Dict[str, Any]:
    """Generate an officer-ready review note with mandatory Human-in-the-Loop lock."""
    mf = stage2_out["main_form"]
    comp = stage3_out["completeness_check"]
    discs = stage3_out["flagged_discrepancies"]
    overall = stage3_out["overall_verification_status"]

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

    action_items: List[str] = []
    for d in discs:
        action_items.append(f"Resolve cross-document discrepancy -> {d}")
    for m in comp["missing_fields"]:
        action_items.append(f"Obtain missing mandatory KYC item -> {m}")
    if not action_items:
        action_items.append("Confirm synthetic check pass and complete human credit officer sign-off.")

    turnover_str = f"INR {mf['declared_annual_turnover_inr']:,}" if mf["declared_annual_turnover_inr"] is not None else "MISSING (null)"
    loan_str = f"INR {mf['requested_loan_amount_inr']:,}" if mf["requested_loan_amount_inr"] is not None else "MISSING (null)"
    tenure_str = f"{mf['requested_tenure_months']} months" if mf["requested_tenure_months"] is not None else "MISSING (null)"

    summary = (
        f"Merchant {mf['merchant_trade_name']} ({stage1_out['merchant_alias']}, {mf['locality']}, Bengaluru) "
        f"submitted a loan request of {loan_str} over {tenure_str} against declared annual turnover of {turnover_str}. "
        f"Automated Stage 3 checks returned {overall} ({len(discs)} cross-document discrepancy/ies, "
        f"{comp['missing_count']} missing KYC field(s)). Final credit decision remains strictly locked for human officer review."
    )

    stage4_out = {
        "application_id": stage1_out["application_id"],
        "stage": "STAGE_4_OFFICER_SUMMARY",
        "merchant_alias": stage1_out["merchant_alias"],
        "merchant_trade_name": mf["merchant_trade_name"],
        "approval_status": "PENDING_OFFICER_SIGN_OFF",
        "ai_decision_prohibited": True,
        "risk_rating": risk_rating,
        "recommended_next_action": next_action,
        "executive_summary": summary,
        "action_items_for_officer": action_items,
        "audit_trail": {
            "stage_1_gate": stage1_out["gate_1_status"],
            "stage_2_gate": stage2_out["gate_2_status"],
            "stage_3_gate": stage3_out["gate_3_status"],
            "stage_4_gate": "PASS",
            "prompt_version": stage2_out["prompt_version"],
        },
        "gate_4_status": "PASS",
    }
    validate_stage_4(stage4_out)
    return stage4_out


def validate_stage_4(stage4_out: Dict[str, Any]) -> None:
    """Validation Gate 4: hard Human-in-the-Loop lock against autonomous AI credit decisions."""
    if stage4_out.get("approval_status") != "PENDING_OFFICER_SIGN_OFF":
        raise ValidationGateError("Gate 4 guardrail violation: approval_status must be PENDING_OFFICER_SIGN_OFF.")
    if stage4_out.get("ai_decision_prohibited") is not True:
        raise ValidationGateError("Gate 4 guardrail violation: ai_decision_prohibited must be True.")
    serialized = json.dumps(stage4_out).upper()
    for forbidden in PROHIBITED_DECISION_STRINGS:
        if forbidden in serialized:
            raise ValidationGateError(f"Gate 4 guardrail violation: forbidden token {forbidden} found.")


def format_officer_note(s1: Dict[str, Any], s2: Dict[str, Any], s3: Dict[str, Any], s4: Dict[str, Any]) -> str:
    """Render a clean human-readable officer review note."""
    mf = s2["main_form"]
    cc = s3["cross_document_checks"]
    lines = [
        "========================================================================",
        f"PAYSPHERE OFFICER KYC & LOAN REVIEW NOTE — {s4['application_id']}",
        "========================================================================",
        f"Merchant Alias     : {s4['merchant_alias']}",
        f"Trade Name         : {mf['merchant_trade_name']} ({mf['locality']}, Bengaluru)",
        f"Business Category  : {mf['business_category']}",
        f"Verification Status: {s3['overall_verification_status']}",
        f"Risk Rating        : {s4['risk_rating']}",
        f"Approval Lock      : {s4['approval_status']} (AI Auto-Decision Prohibited)",
        "------------------------------------------------------------------------",
        "EXTRACTED & CROSS-CHECKED FIGURES (MAIN FORM vs. ATTACHMENTS)",
        "------------------------------------------------------------------------",
        f"1. Annual Turnover : {cc['annual_turnover']['status']} | Form={cc['annual_turnover']['main_form_value']} | Bank={cc['annual_turnover']['attachment_value']} | Var={cc['annual_turnover']['variance_inr']}",
        f"2. Loan Amount     : {cc['loan_amount']['status']} | Form={cc['loan_amount']['main_form_value']} | Mandate={cc['loan_amount']['attachment_value']} | Var={cc['loan_amount']['variance_inr']}",
        f"3. Loan Tenure     : {cc['loan_tenure']['status']} | Form={cc['loan_tenure']['main_form_value']} | Mandate={cc['loan_tenure']['attachment_value']} | Var={cc['loan_tenure']['variance_months']}",
        f"4. GSTIN           : {cc['gstin_id']['status']} | Form={cc['gstin_id']['main_form_value']} | Cert={cc['gstin_id']['gst_certificate_value']}",
        f"5. Registration ID : {cc['registration_id']['status']} | Form={cc['registration_id']['main_form_value']} | RegDoc={cc['registration_id']['business_registration_value']}",
        "------------------------------------------------------------------------",
        f"COMPLETENESS CHECK : {s3['completeness_check']['status']} (Missing: {s3['completeness_check']['missing_fields'] or 'None'})",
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
            f"Pipeline Audit Gates: S1={s1['gate_1_status']} | S2={s2['gate_2_status']} | S3={s3['gate_3_status']} | S4={s4['gate_4_status']} | Prompt={s2['prompt_version']}",
            "Officer Sign-Off    : ___________________________   Date: ____________",
            "========================================================================",
        ]
    )
    return "\n".join(lines) + "\n"


def process_single_application(raw_text: str, application_id: str, prompt_version: str = "v1.2") -> Dict[str, Any]:
    """Run all 4 chained stages on a single application text."""
    s1 = run_stage_1(raw_text, application_id)
    s2 = run_stage_2(s1, prompt_version=prompt_version)
    s3 = run_stage_3(s2, prompt_version=prompt_version)
    s4 = run_stage_4(s1, s2, s3)
    return {
        "application_id": application_id,
        "stage_1": s1,
        "stage_2": s2,
        "stage_3": s3,
        "stage_4": s4,
    }


def run_batch(prompt_version: str = "v1.2", write_outputs: bool = True) -> List[Dict[str, Any]]:
    """Process all 50 synthetic applications and write summary JSON, CSV, and officer notes."""
    txt_files = sorted(APPS_DIR.glob("APP_*.txt"))
    if not txt_files:
        raise FileNotFoundError(f"No synthetic application files found in {APPS_DIR}")

    results: List[Dict[str, Any]] = []
    for txt_path in txt_files:
        app_id = txt_path.stem
        raw_text = txt_path.read_text(encoding="utf-8")
        results.append(process_single_application(raw_text, app_id, prompt_version=prompt_version))

    if write_outputs:
        OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        NOTES_DIR.mkdir(parents=True, exist_ok=True)

        # Remove sanitized_document_text duplication inside compact summaries JSON?
        # Keep full structured trace without huge raw duplicated text, or keep concise.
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

        (OUTPUTS_DIR / "all_50_summaries.json").write_text(
            json.dumps(compact_summaries, indent=2), encoding="utf-8"
        )

        csv_path = OUTPUTS_DIR / "completeness_and_failure_report.csv"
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
            "discrepancy_count",
            "annual_turnover_status",
            "turnover_variance_inr",
            "loan_amount_status",
            "loan_amount_variance_inr",
            "loan_tenure_status",
            "loan_tenure_variance_months",
            "gstin_status",
            "registration_id_status",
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
                        "merchant_trade_name": s2["main_form"]["merchant_trade_name"],
                        "locality": s2["main_form"]["locality"],
                        "overall_verification_status": s3["overall_verification_status"],
                        "risk_rating": s4["risk_rating"],
                        "completeness_status": s3["completeness_check"]["status"],
                        "missing_count": s3["completeness_check"]["missing_count"],
                        "missing_fields": "; ".join(s3["completeness_check"]["missing_fields"]),
                        "discrepancy_count": s3["discrepancy_count"],
                        "annual_turnover_status": cc["annual_turnover"]["status"],
                        "turnover_variance_inr": cc["annual_turnover"]["variance_inr"],
                        "loan_amount_status": cc["loan_amount"]["status"],
                        "loan_amount_variance_inr": cc["loan_amount"]["variance_inr"],
                        "loan_tenure_status": cc["loan_tenure"]["status"],
                        "loan_tenure_variance_months": cc["loan_tenure"]["variance_months"],
                        "gstin_status": cc["gstin_id"]["status"],
                        "registration_id_status": cc["registration_id"]["status"],
                        "approval_status": s4["approval_status"],
                    }
                )

        for res in results:
            note_text = format_officer_note(res["stage_1"], res["stage_2"], res["stage_3"], res["stage_4"])
            (NOTES_DIR / f"{res['application_id']}_note.txt").write_text(note_text, encoding="utf-8")

        print(f"Processed {len(results)} applications -> {OUTPUTS_DIR}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PaySphere 4-Stage KYC & Loan Pipeline.")
    parser.add_argument(
        "--prompt-version",
        choices=["v1.0", "v1.1", "v1.2"],
        default="v1.2",
        help="Prompt architecture version to execute (default: v1.2).",
    )
    args = parser.parse_args()
    results = run_batch(prompt_version=args.prompt_version, write_outputs=(args.prompt_version == "v1.2"))

    passed = sum(1 for r in results if r["stage_3"]["overall_verification_status"] == "ALL_CHECKS_PASSED")
    flagged = len(results) - passed
    print(f"Prompt Version {args.prompt_version}: {passed} passed, {flagged} flagged/incomplete out of {len(results)}.")


if __name__ == "__main__":
    main()
