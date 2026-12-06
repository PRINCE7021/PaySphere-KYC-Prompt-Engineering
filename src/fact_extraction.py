"""Stage 2: LLM-Assisted & Deterministic Fallback Fact Extraction for PaySphere.

Loads versioned prompt templates from `prompts/prompt_library.md` via
`PromptLibraryLoader`, executes Stage 2 extraction via `LLMClient` when API
credentials are available, or explicitly invokes deterministic Python regex
extraction as a labeled fallback (`extraction_method="deterministic_python_fallback"`).

Never pretends regex output came from an LLM and never coerces absent fields
to zero under v1.1/v1.2.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from llm_client import LLMClient, LLMUnavailableError, PromptLibraryLoader
from validation import CANONICAL_STAGE2_FIELDS, ValidationGateError, validate_stage_2


SECTION_MARKERS: List[Tuple[str, str]] = [
    ("main_form", "[SECTION 1: MAIN APPLICATION FORM]"),
    ("gst_certificate", "[SECTION 2: ATTACHMENT — GST CERTIFICATE]"),
    ("bank_statement", "[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]"),
    ("business_registration", "[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]"),
]

FIELD_EXPECTED_LABELS: Dict[str, Tuple[str, ...]] = {
    "main_form.merchant_trade_name": ("merchant trade name",),
    "main_form.city": ("city / hub", "business locality"),
    "main_form.locality": ("business locality",),
    "main_form.business_category": ("business category",),
    "main_form.declared_annual_turnover_inr": ("declared annual turnover",),
    "main_form.requested_loan_amount_inr": ("requested loan amount",),
    "main_form.requested_tenure_months": ("requested loan tenure",),
    "main_form.declared_gstin": ("declared gstin",),
    "main_form.declared_registration_id": ("declared registration id",),
    "main_form.kyc_fields.beneficial_owner_declared": ("beneficial owner declared",),
    "main_form.kyc_fields.cancelled_cheque_attached": ("cancelled cheque attached",),
    "main_form.kyc_fields.address_proof_attached": ("address proof attached",),
    "main_form.kyc_fields.kyc_declaration_signed": ("kyc declaration signed",),
    "gst_certificate.gstin": ("certificate gstin",),
    "gst_certificate.gst_reported_turnover_inr": ("gst reported turnover",),
    "gst_certificate.gst_status": ("registration status",),
    "bank_statement_summary.bank_reference": ("bank reference",),
    "bank_statement_summary.verified_annual_credit_inr": ("12m verified credits",),
    "bank_statement_summary.cancelled_cheque_verified": ("cancelled cheque verified",),
    "nach_mandate.mandate_loan_amount_inr": ("mandate loan amount",),
    "nach_mandate.mandate_tenure_months": ("mandate loan tenure",),
    "business_registration.registration_id": ("registration id",),
    "business_registration.entity_type": ("entity type",),
    "business_registration.registered_city": ("registered city",),
    "business_registration.address_proof_verified": ("address proof verified",),
    "business_registration.beneficial_owner_verified": ("beneficial owner verified",),
}


def split_sections(sanitized_text: str) -> Dict[str, str]:
    """Split sanitized packet text into logical document sections."""
    positions: List[Tuple[int, str]] = []
    for key, marker in SECTION_MARKERS:
        pos = sanitized_text.find(marker)
        if pos != -1:
            positions.append((pos, key))
    positions.sort()

    sections: Dict[str, str] = {}
    for i, (start_pos, key) in enumerate(positions):
        end_pos = positions[i + 1][0] if i + 1 < len(positions) else len(sanitized_text)
        sections[key] = sanitized_text[start_pos:end_pos]
    return sections


def _extract_field_with_evidence(section_text: str, label: str) -> Tuple[Optional[str], str]:
    """Extract value and verbatim source line for `Label : Value`."""
    pattern = re.compile(rf"^({re.escape(label)}\s*:\s*(.+))$", re.MULTILINE)
    match = pattern.search(section_text)
    if not match:
        return None, f"{label} : [ABSENT_FROM_DOCUMENT]"
    raw_line = match.group(1).strip()
    val = match.group(2).strip()
    if val in {"", "[NOT PROVIDED]", "N/A", "NONE", "null"}:
        return None, raw_line
    return val, raw_line


def _parse_inr(raw_val: Optional[str], coerce_missing_zero: bool = False) -> Optional[int]:
    if raw_val is None:
        return 0 if coerce_missing_zero else None
    digits = re.sub(r"[^\d]", "", raw_val)
    if not digits:
        return 0 if coerce_missing_zero else None
    return int(digits)


def _parse_months(raw_val: Optional[str], coerce_missing_zero: bool = False) -> Optional[int]:
    if raw_val is None:
        return 0 if coerce_missing_zero else None
    match = re.search(r"\d+", raw_val)
    if not match:
        return 0 if coerce_missing_zero else None
    return int(match.group(0))


def _parse_bool(raw_val: Optional[str]) -> Optional[bool]:
    if raw_val is None:
        return None
    upper = raw_val.upper()
    if upper in {"YES", "TRUE", "VERIFIED"}:
        return True
    if upper in {"NO", "FALSE", "MISSING"}:
        return False
    return None


def _make_provenance_entry(
    field_name: str,
    value: Any,
    source_document: str,
    source_evidence: str,
    confidence: float,
    evidence_verified: bool = True,
    extraction_status: Optional[str] = None,
) -> Dict[str, Any]:
    return {
        "field_name": field_name,
        "value": value,
        "source_document": source_document,
        "source_evidence": source_evidence,
        "extraction_status": extraction_status or ("MISSING" if value is None else "EXTRACTED"),
        "confidence": float(confidence),
        "evidence_verified": evidence_verified,
    }


def extract_deterministic(
    stage1_out: Dict[str, Any],
    prompt_version: str = "v1.2",
) -> Dict[str, Any]:
    """Deterministic Python baseline/fallback extractor with complete 26-field provenance."""
    sanitized_text = stage1_out["sanitized_document_text"]
    sections = split_sections(sanitized_text)
    mf_txt = sections.get("main_form", "")
    gst_txt = sections.get("gst_certificate", "")
    bank_txt = sections.get("bank_statement", "")
    reg_txt = sections.get("business_registration", "")

    # v1.0 reproduces the initial missing-value bug (null -> 0); v1.1/v1.2 strictly preserve null.
    coerce_zero = prompt_version == "v1.0"

    trade_name, ev_trade = _extract_field_with_evidence(mf_txt, "Merchant Trade Name")
    city_raw, ev_city = _extract_field_with_evidence(sanitized_text, "City / Hub")
    city = city_raw.split(",")[0].strip() if (city_raw and "," in city_raw) else city_raw
    loc_raw, ev_loc = _extract_field_with_evidence(mf_txt, "Business Locality")
    locality = loc_raw.split(",")[0].strip() if (loc_raw and "," in loc_raw) else loc_raw
    category, ev_cat = _extract_field_with_evidence(mf_txt, "Business Category")

    raw_turn, ev_turn = _extract_field_with_evidence(mf_txt, "Declared Annual Turnover")
    raw_loan, ev_loan = _extract_field_with_evidence(mf_txt, "Requested Loan Amount")
    raw_ten, ev_ten = _extract_field_with_evidence(mf_txt, "Requested Loan Tenure")
    decl_gstin, ev_dgstin = _extract_field_with_evidence(mf_txt, "Declared GSTIN")
    decl_reg, ev_dreg = _extract_field_with_evidence(mf_txt, "Declared Registration ID")

    raw_bo, ev_bo = _extract_field_with_evidence(mf_txt, "Beneficial Owner Declared")
    raw_chq, ev_chq = _extract_field_with_evidence(mf_txt, "Cancelled Cheque Attached")
    raw_addr, ev_addr = _extract_field_with_evidence(mf_txt, "Address Proof Attached")
    raw_sign, ev_sign = _extract_field_with_evidence(mf_txt, "KYC Declaration Signed")

    cert_gstin, ev_cgstin = _extract_field_with_evidence(gst_txt, "Certificate GSTIN")
    raw_gst_turn, ev_gst_turn = _extract_field_with_evidence(gst_txt, "GST Reported Turnover")
    gst_status, ev_gst_stat = _extract_field_with_evidence(gst_txt, "Registration Status")

    raw_bank_ref, ev_bank_ref = _extract_field_with_evidence(bank_txt, "Bank Reference")
    raw_credits, ev_credits = _extract_field_with_evidence(bank_txt, "12M Verified Credits")
    raw_m_loan, ev_m_loan = _extract_field_with_evidence(bank_txt, "Mandate Loan Amount")
    raw_m_ten, ev_m_ten = _extract_field_with_evidence(bank_txt, "Mandate Loan Tenure")
    raw_chq_v, ev_chq_v = _extract_field_with_evidence(bank_txt, "Cancelled Cheque Verified")

    reg_id, ev_reg_id = _extract_field_with_evidence(reg_txt, "Registration ID")
    entity_type, ev_ent = _extract_field_with_evidence(reg_txt, "Entity Type")
    reg_city_raw, ev_reg_city = _extract_field_with_evidence(reg_txt, "Registered City")
    reg_city = reg_city_raw.split("(")[0].strip() if (reg_city_raw and "(" in reg_city_raw) else reg_city_raw
    raw_addr_v, ev_addr_v = _extract_field_with_evidence(reg_txt, "Address Proof Verified")
    raw_bo_v, ev_bo_v = _extract_field_with_evidence(reg_txt, "Beneficial Owner Verified")

    form_turnover = _parse_inr(raw_turn, coerce_zero)
    form_loan = _parse_inr(raw_loan, coerce_zero)
    form_tenure = _parse_months(raw_ten, coerce_zero)
    gst_turnover = _parse_inr(raw_gst_turn, coerce_zero)
    bank_credits = _parse_inr(raw_credits, coerce_zero)
    mandate_loan = _parse_inr(raw_m_loan, coerce_zero)
    mandate_tenure = _parse_months(raw_m_ten, coerce_zero)

    bo_decl = _parse_bool(raw_bo)
    chq_att = _parse_bool(raw_chq)
    addr_att = _parse_bool(raw_addr)
    kyc_sign = _parse_bool(raw_sign)
    chq_ver = _parse_bool(raw_chq_v)
    addr_ver = _parse_bool(raw_addr_v)
    bo_ver = _parse_bool(raw_bo_v)

    notes: List[str] = []
    if coerce_zero:
        if raw_turn is None:
            notes.append("v1.0_baseline_coerced_missing_turnover_to_0")
        if raw_ten is None:
            notes.append("v1.0_baseline_coerced_missing_tenure_to_0")

    extracted_fields = [
        _make_provenance_entry("main_form.merchant_trade_name", trade_name, "MAIN_APPLICATION_FORM", ev_trade, 1.0),
        _make_provenance_entry("main_form.city", city, "MAIN_APPLICATION_FORM", ev_city, 1.0),
        _make_provenance_entry("main_form.locality", locality, "MAIN_APPLICATION_FORM", ev_loc, 1.0),
        _make_provenance_entry("main_form.business_category", category, "MAIN_APPLICATION_FORM", ev_cat, 1.0),
        _make_provenance_entry("main_form.declared_annual_turnover_inr", form_turnover, "MAIN_APPLICATION_FORM", ev_turn, 1.0),
        _make_provenance_entry("main_form.requested_loan_amount_inr", form_loan, "MAIN_APPLICATION_FORM", ev_loan, 1.0),
        _make_provenance_entry("main_form.requested_tenure_months", form_tenure, "MAIN_APPLICATION_FORM", ev_ten, 1.0),
        _make_provenance_entry("main_form.declared_gstin", decl_gstin, "MAIN_APPLICATION_FORM", ev_dgstin, 1.0),
        _make_provenance_entry("main_form.declared_registration_id", decl_reg, "MAIN_APPLICATION_FORM", ev_dreg, 1.0),
        _make_provenance_entry("main_form.kyc_fields.beneficial_owner_declared", bo_decl, "MAIN_APPLICATION_FORM", ev_bo, 1.0),
        _make_provenance_entry("main_form.kyc_fields.cancelled_cheque_attached", chq_att, "MAIN_APPLICATION_FORM", ev_chq, 1.0),
        _make_provenance_entry("main_form.kyc_fields.address_proof_attached", addr_att, "MAIN_APPLICATION_FORM", ev_addr, 1.0),
        _make_provenance_entry("main_form.kyc_fields.kyc_declaration_signed", kyc_sign, "MAIN_APPLICATION_FORM", ev_sign, 1.0),
        _make_provenance_entry("gst_certificate.gstin", cert_gstin, "GST_CERTIFICATE", ev_cgstin, 1.0),
        _make_provenance_entry("gst_certificate.gst_reported_turnover_inr", gst_turnover, "GST_CERTIFICATE", ev_gst_turn, 1.0),
        _make_provenance_entry("gst_certificate.gst_status", gst_status, "GST_CERTIFICATE", ev_gst_stat, 1.0),
        _make_provenance_entry("bank_statement_summary.bank_reference", raw_bank_ref, "BANK_STATEMENT_SUMMARY", ev_bank_ref, 1.0),
        _make_provenance_entry("bank_statement_summary.verified_annual_credit_inr", bank_credits, "BANK_STATEMENT_SUMMARY", ev_credits, 1.0),
        _make_provenance_entry("bank_statement_summary.cancelled_cheque_verified", chq_ver, "BANK_STATEMENT_SUMMARY", ev_chq_v, 1.0),
        _make_provenance_entry("nach_mandate.mandate_loan_amount_inr", mandate_loan, "NACH_MANDATE", ev_m_loan, 1.0),
        _make_provenance_entry("nach_mandate.mandate_tenure_months", mandate_tenure, "NACH_MANDATE", ev_m_ten, 1.0),
        _make_provenance_entry("business_registration.registration_id", reg_id, "BUSINESS_REGISTRATION_DOCUMENT", ev_reg_id, 1.0),
        _make_provenance_entry("business_registration.entity_type", entity_type, "BUSINESS_REGISTRATION_DOCUMENT", ev_ent, 1.0),
        _make_provenance_entry("business_registration.registered_city", reg_city, "BUSINESS_REGISTRATION_DOCUMENT", ev_reg_city, 1.0),
        _make_provenance_entry("business_registration.address_proof_verified", addr_ver, "BUSINESS_REGISTRATION_DOCUMENT", ev_addr_v, 1.0),
        _make_provenance_entry("business_registration.beneficial_owner_verified", bo_ver, "BUSINESS_REGISTRATION_DOCUMENT", ev_bo_v, 1.0),
    ]

    result = {
        "application_id": stage1_out["application_id"],
        "stage": "STAGE_2_FACT_EXTRACTION",
        "prompt_id": "CHAIN_STAGE_2_EXTRACT",
        "prompt_version": prompt_version,
        "extraction_method": "deterministic_python_fallback",
        "llm_model": None,
        "api_status": "NOT_CALLED_DETERMINISTIC",
        "main_form": {
            "merchant_trade_name": trade_name,
            "city": city,
            "locality": locality,
            "business_category": category,
            "declared_annual_turnover_inr": form_turnover,
            "requested_loan_amount_inr": form_loan,
            "requested_tenure_months": form_tenure,
            "declared_gstin": decl_gstin,
            "declared_registration_id": decl_reg,
            "kyc_fields": {
                "beneficial_owner_declared": bo_decl,
                "cancelled_cheque_attached": chq_att,
                "address_proof_attached": addr_att,
                "kyc_declaration_signed": kyc_sign,
            },
        },
        "attachments": {
            "gst_certificate": {
                "gstin": cert_gstin,
                "gst_reported_turnover_inr": gst_turnover,
                "gst_status": gst_status,
            },
            "bank_statement_summary": {
                "bank_reference": raw_bank_ref,
                "verified_annual_credit_inr": bank_credits,
                "mandate_loan_amount_inr": mandate_loan,
                "mandate_tenure_months": mandate_tenure,
                "cancelled_cheque_verified": chq_ver,
            },
            "nach_mandate": {
                "mandate_loan_amount_inr": mandate_loan,
                "mandate_tenure_months": mandate_tenure,
            },
            "business_registration": {
                "registration_id": reg_id,
                "entity_type": entity_type,
                "registered_city": reg_city,
                "address_proof_verified": addr_ver,
                "beneficial_owner_verified": bo_ver,
            },
        },
        "extracted_fields": extracted_fields,
        "extraction_notes": notes,
        "gate_2_status": "PASS",
    }
    validate_stage_2(result)
    return result


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _section_for_source_document(sanitized_text: str, source_document: str) -> str:
    sections = split_sections(sanitized_text)
    if source_document == "MAIN_APPLICATION_FORM":
        # Include packet header lines up to [SECTION 2 so "City / Hub" is valid MAIN_APPLICATION_FORM evidence.
        sec2_idx = sanitized_text.find("[SECTION 2:")
        return sanitized_text[:sec2_idx] if sec2_idx != -1 else sections.get("main_form", "")
    if source_document == "GST_CERTIFICATE":
        return sections.get("gst_certificate", "")
    if source_document in {"BANK_STATEMENT_SUMMARY", "NACH_MANDATE"}:
        return sections.get("bank_statement", "")
    if source_document == "BUSINESS_REGISTRATION_DOCUMENT":
        return sections.get("business_registration", "")
    return ""


def _resolve_field_container(stage2_out: Dict[str, Any], canonical_name: str) -> Tuple[Dict[str, Any], str]:
    mf = stage2_out["main_form"]
    att = stage2_out["attachments"]
    if canonical_name.startswith("main_form.kyc_fields."):
        return mf["kyc_fields"], canonical_name.split(".", 2)[2]
    if canonical_name.startswith("main_form."):
        return mf, canonical_name.split(".", 1)[1]
    blk, key = canonical_name.split(".", 1)
    return att[blk], key


def _evidence_supports_value(
    field_name: str,
    value: Any,
    source_evidence: str,
    section_text: str,
) -> Tuple[bool, str]:
    """Verify source_evidence is meaningful, field-specific, present in section_text, and matches value."""
    norm_sec = _norm_ws(section_text)
    norm_ev = _norm_ws(source_evidence)
    if not norm_ev:
        return False, "empty source_evidence"

    expected_labels = FIELD_EXPECTED_LABELS.get(field_name, ())

    # Explicit absent sentinel only allowed when value is None AND field is truly absent/missing in section
    if "[ABSENT_FROM_DOCUMENT]" in source_evidence:
        if value is not None:
            return False, "non-null value cannot cite [ABSENT_FROM_DOCUMENT]"
        for lbl in expected_labels:
            pat = re.compile(rf"^{re.escape(lbl)}\s*:\s*(.+)$", re.MULTILINE | re.IGNORECASE)
            m = pat.search(section_text)
            if m and m.group(1).strip().upper() not in {"", "[NOT PROVIDED]", "N/A", "NONE", "NULL"}:
                return False, f"field '{field_name}' claimed [ABSENT_FROM_DOCUMENT] but present in section"
        return True, "absent sentinel verified against section"

    if ":" not in source_evidence or len(source_evidence.strip()) < 8:
        return False, "source_evidence lacks meaningful 'Label : Value' citation"

    lhs, rhs_raw = source_evidence.split(":", 1)
    lhs_norm = _norm_ws(lhs)
    if expected_labels and not any(lbl in lhs_norm for lbl in expected_labels):
        return False, f"source_evidence label '{lhs.strip()}' does not match '{field_name}'"

    if norm_ev not in norm_sec:
        return False, "source_evidence substring not found in sanitized document section"

    rhs = rhs_raw.strip()
    rhs_upper = rhs.upper()
    is_missing_marker = rhs_upper in {"", "[NOT PROVIDED]", "N/A", "NONE", "NULL"}

    if value is None:
        if is_missing_marker:
            return True, "grounded null ([NOT PROVIDED])"
        return False, "null value cites non-missing source_evidence"

    if is_missing_marker:
        return False, "non-null value cites [NOT PROVIDED] evidence"

    if isinstance(value, bool):
        if value is True and any(tok in rhs_upper for tok in ("YES", "TRUE", "VERIFIED")):
            return True, "grounded bool True"
        if value is False and any(tok in rhs_upper for tok in ("NO", "FALSE", "MISSING")):
            return True, "grounded bool False"
        return False, f"bool value {value} disagrees with evidence '{rhs}'"

    if isinstance(value, (int, float)):
        nums = re.findall(r"\d+", rhs.replace(",", ""))
        target = str(int(value))
        if target in nums:
            return True, "grounded numeric"
        return False, f"numeric value {value} not found in evidence '{rhs}'"

    if isinstance(value, str):
        if _norm_ws(value) in _norm_ws(rhs):
            return True, "grounded string"
        return False, f"string value '{value}' not found in evidence '{rhs}'"

    return False, f"unsupported value type {type(value).__name__}"


def _validate_and_ground_llm_evidence(
    parsed: Dict[str, Any],
    stage1_out: Dict[str, Any],
) -> Dict[str, Any]:
    """Enforce strict Stage 2 schema, reject missing provenance, and verify evidence against sanitized input."""
    sanitized_text = stage1_out["sanitized_document_text"]

    # Step 1: Reject missing/incomplete schema or missing provenance keys immediately (never silent pass).
    validate_stage_2(parsed)

    parsed.setdefault("extraction_notes", [])
    unverified_fields: List[str] = []
    missing_fields: List[str] = []
    verified_count = 0

    for entry in parsed["extracted_fields"]:
        fname = entry["field_name"]
        val = entry["value"]
        sdoc = entry["source_document"]
        sevid = entry["source_evidence"]

        # Verify provenance value agrees with structured block if canonical field
        if fname in CANONICAL_STAGE2_FIELDS:
            container, leaf_key = _resolve_field_container(parsed, fname)
            struct_val = container.get(leaf_key)
            if type(struct_val) is not type(val) or struct_val != val:
                reason = f"provenance value ({val!r}) conflicts with structured field ({struct_val!r})"
                container[leaf_key] = None
                entry["value"] = None
                entry["extraction_status"] = "UNVERIFIABLE"
                entry["confidence"] = 0.0
                entry["evidence_verified"] = False
                entry["verification_note"] = reason
                unverified_fields.append(fname)
                parsed["extraction_notes"].append(f"ungrounded_field_marked_unverifiable:{fname}:{reason}")
                continue

        sec_text = _section_for_source_document(sanitized_text, sdoc)
        ok, reason = _evidence_supports_value(fname, val, sevid, sec_text)
        if not ok:
            if fname in CANONICAL_STAGE2_FIELDS:
                container, leaf_key = _resolve_field_container(parsed, fname)
                container[leaf_key] = None
                # Also sync bank_statement_summary mirror keys if nach_mandate downgraded
                if fname == "nach_mandate.mandate_loan_amount_inr":
                    parsed["attachments"]["bank_statement_summary"]["mandate_loan_amount_inr"] = None
                elif fname == "nach_mandate.mandate_tenure_months":
                    parsed["attachments"]["bank_statement_summary"]["mandate_tenure_months"] = None
            entry["value"] = None
            entry["extraction_status"] = "UNVERIFIABLE"
            entry["confidence"] = 0.0
            entry["evidence_verified"] = False
            entry["verification_note"] = reason
            unverified_fields.append(fname)
            parsed["extraction_notes"].append(f"ungrounded_field_marked_unverifiable:{fname}:{reason}")
        else:
            entry["evidence_verified"] = True
            if val is None:
                entry["extraction_status"] = "MISSING"
                missing_fields.append(fname)
            else:
                entry["extraction_status"] = "EXTRACTED"
                verified_count += 1

    # Re-run strict Stage 2 gate after sanitizing ungrounded values to None
    validate_stage_2(parsed)
    parsed["provenance_audit"] = {
        "total_entries": len(parsed["extracted_fields"]),
        "verified_extracted_count": verified_count,
        "grounded_missing_count": len(missing_fields),
        "unverifiable_downgraded_fields": unverified_fields,
        "status": "PASS_WITH_UNVERIFIABLE_FIELDS" if unverified_fields else "PASS_ALL_GROUNDED",
    }
    return parsed


def extract_facts(
    stage1_out: Dict[str, Any],
    prompt_version: str = "v1.2",
    mode: str = "auto",
    llm_client: Optional[LLMClient] = None,
    prompt_loader: Optional[PromptLibraryLoader] = None,
) -> Dict[str, Any]:
    """Extract structured facts using LLM API or explicit deterministic fallback.

    Args:
        stage1_out: Verified output from `pii_scrubber.scrub_pii`.
        prompt_version: Version loaded from `prompts/prompt_library.md` (`v1.0`, `v1.1`, `v1.2`).
        mode:
          - `deterministic`: Run deterministic Python extraction directly.
          - `llm`: Require live LLM API; raise `LLMUnavailableError` if unconfigured or failed.
          - `auto`: Use live LLM API if configured; fall back explicitly to deterministic Python
                    with `api_status="API_UNAVAILABLE_FALLBACK_USED"` if unavailable.
    """
    if mode not in {"auto", "llm", "deterministic"}:
        raise ValueError(f"Invalid extraction mode '{mode}'; expected auto|llm|deterministic.")

    if mode == "deterministic":
        return extract_deterministic(stage1_out, prompt_version=prompt_version)

    loader = prompt_loader or PromptLibraryLoader()
    client = llm_client or LLMClient(role="fast")

    rendered_prompt = loader.render_prompt(
        "CHAIN_STAGE_2_EXTRACT",
        version=prompt_version,
        APPLICATION_ID=stage1_out["application_id"],
        MERCHANT_ALIAS=stage1_out["merchant_alias"],
        SANITIZED_DOCUMENT_TEXT=stage1_out["sanitized_document_text"],
    )

    resp = client.complete_json(rendered_prompt)
    fallback_reason: Optional[str] = None
    fallback_status = f"{resp.status}_FALLBACK_USED"

    if resp.status == "OK" and resp.parsed_json is not None:
        parsed = resp.parsed_json
        if not isinstance(parsed, dict):
            fallback_reason = "LLM returned non-object Stage 2 JSON."
            fallback_status = "INVALID_LLM_STAGE2_FALLBACK_USED"
        else:
            parsed.setdefault("application_id", stage1_out["application_id"])
            if parsed["application_id"] != stage1_out["application_id"]:
                msg = (
                    f"Gate 2 failed: application_id mismatch in LLM response "
                    f"({parsed['application_id']!r} != {stage1_out['application_id']!r})."
                )
                if mode == "llm":
                    raise ValidationGateError(msg)
                fallback_reason = msg
                fallback_status = "INVALID_LLM_STAGE2_FALLBACK_USED"
            else:
                try:
                    # Strictly validate schema + provenance + ground evidence against sanitized input
                    parsed = _validate_and_ground_llm_evidence(parsed, stage1_out)
                    parsed["stage"] = "STAGE_2_FACT_EXTRACTION"
                    parsed["prompt_id"] = "CHAIN_STAGE_2_EXTRACT"
                    parsed["prompt_version"] = prompt_version
                    parsed["extraction_method"] = "llm_api"
                    parsed["llm_model"] = resp.model_name
                    parsed["api_status"] = (
                        "OK_WITH_UNVERIFIABLE_FIELDS"
                        if parsed["provenance_audit"]["unverifiable_downgraded_fields"]
                        else "OK"
                    )
                    parsed["llm_latency_ms"] = resp.latency_ms
                    parsed["llm_tokens"] = resp.total_tokens
                    parsed["gate_2_status"] = "PASS"
                    return parsed
                except ValidationGateError as exc:
                    if mode == "llm":
                        raise
                    fallback_reason = str(exc)
                    fallback_status = "INVALID_LLM_STAGE2_FALLBACK_USED"

        if mode == "llm":
            raise ValidationGateError(
                fallback_reason or f"Stage 2 LLM response for {stage1_out['application_id']} failed schema validation."
            )

    if mode == "llm":
        raise LLMUnavailableError(
            f"LLM extraction failed/unavailable ({resp.status}): {resp.error}"
        )

    # Explicit transparent fallback under mode="auto" (never labels invalid/unavailable response OK)
    fallback = extract_deterministic(stage1_out, prompt_version=prompt_version)
    fallback["api_status"] = fallback_status
    fallback["extraction_notes"].append(
        f"llm_fallback_reason: {fallback_reason or resp.error}"
    )
    fallback["prompt_rendered_chars"] = len(rendered_prompt)
    return fallback
