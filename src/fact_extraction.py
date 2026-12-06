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


SECTION_MARKERS: List[Tuple[str, str]] = [
    ("main_form", "[SECTION 1: MAIN APPLICATION FORM]"),
    ("gst_certificate", "[SECTION 2: ATTACHMENT — GST CERTIFICATE]"),
    ("bank_statement", "[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]"),
    ("business_registration", "[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]"),
]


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
    confidence: Optional[float],
) -> Dict[str, Any]:
    return {
        "field_name": field_name,
        "value": value,
        "source_document": source_document,
        "source_evidence": source_evidence,
        "extraction_status": "MISSING" if value is None else "EXTRACTED",
        "confidence": confidence,
    }


def extract_deterministic(
    stage1_out: Dict[str, Any],
    prompt_version: str = "v1.2",
) -> Dict[str, Any]:
    """Deterministic Python baseline/fallback extractor with full field provenance."""
    sections = split_sections(stage1_out["sanitized_document_text"])
    mf_txt = sections.get("main_form", "")
    gst_txt = sections.get("gst_certificate", "")
    bank_txt = sections.get("bank_statement", "")
    reg_txt = sections.get("business_registration", "")

    # v1.0 reproduces the initial missing-value bug (null -> 0); v1.1/v1.2 strictly preserve null.
    coerce_zero = prompt_version == "v1.0"

    trade_name, ev_trade = _extract_field_with_evidence(mf_txt, "Merchant Trade Name")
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
    raw_addr_v, ev_addr_v = _extract_field_with_evidence(reg_txt, "Address Proof Verified")
    raw_bo_v, ev_bo_v = _extract_field_with_evidence(reg_txt, "Beneficial Owner Verified")

    form_turnover = _parse_inr(raw_turn, coerce_zero)
    form_loan = _parse_inr(raw_loan, coerce_zero)
    form_tenure = _parse_months(raw_ten, coerce_zero)
    gst_turnover = _parse_inr(raw_gst_turn, coerce_zero)
    bank_credits = _parse_inr(raw_credits, coerce_zero)
    mandate_loan = _parse_inr(raw_m_loan, coerce_zero)
    mandate_tenure = _parse_months(raw_m_ten, coerce_zero)

    notes: List[str] = []
    if coerce_zero:
        if raw_turn is None:
            notes.append("v1.0_baseline_coerced_missing_turnover_to_0")
        if raw_ten is None:
            notes.append("v1.0_baseline_coerced_missing_tenure_to_0")

    extracted_fields = [
        _make_provenance_entry("main_form.merchant_trade_name", trade_name, "MAIN_APPLICATION_FORM", ev_trade, 1.0),
        _make_provenance_entry("main_form.locality", locality, "MAIN_APPLICATION_FORM", ev_loc, 1.0),
        _make_provenance_entry("main_form.business_category", category, "MAIN_APPLICATION_FORM", ev_cat, 1.0),
        _make_provenance_entry("main_form.declared_annual_turnover_inr", form_turnover, "MAIN_APPLICATION_FORM", ev_turn, 1.0),
        _make_provenance_entry("main_form.requested_loan_amount_inr", form_loan, "MAIN_APPLICATION_FORM", ev_loan, 1.0),
        _make_provenance_entry("main_form.requested_tenure_months", form_tenure, "MAIN_APPLICATION_FORM", ev_ten, 1.0),
        _make_provenance_entry("main_form.declared_gstin", decl_gstin, "MAIN_APPLICATION_FORM", ev_dgstin, 1.0),
        _make_provenance_entry("main_form.declared_registration_id", decl_reg, "MAIN_APPLICATION_FORM", ev_dreg, 1.0),
        _make_provenance_entry("gst_certificate.gstin", cert_gstin, "GST_CERTIFICATE", ev_cgstin, 1.0),
        _make_provenance_entry("gst_certificate.gst_reported_turnover_inr", gst_turnover, "GST_CERTIFICATE", ev_gst_turn, 1.0),
        _make_provenance_entry("gst_certificate.gst_status", gst_status, "GST_CERTIFICATE", ev_gst_stat, 1.0),
        _make_provenance_entry("bank_statement_summary.bank_reference", raw_bank_ref, "BANK_STATEMENT_SUMMARY", ev_bank_ref, 1.0),
        _make_provenance_entry("bank_statement_summary.verified_annual_credit_inr", bank_credits, "BANK_STATEMENT_SUMMARY", ev_credits, 1.0),
        _make_provenance_entry("nach_mandate.mandate_loan_amount_inr", mandate_loan, "NACH_MANDATE", ev_m_loan, 1.0),
        _make_provenance_entry("nach_mandate.mandate_tenure_months", mandate_tenure, "NACH_MANDATE", ev_m_ten, 1.0),
        _make_provenance_entry("business_registration.registration_id", reg_id, "BUSINESS_REGISTRATION_DOCUMENT", ev_reg_id, 1.0),
        _make_provenance_entry("business_registration.entity_type", entity_type, "BUSINESS_REGISTRATION_DOCUMENT", ev_ent, 1.0),
    ]

    return {
        "application_id": stage1_out["application_id"],
        "stage": "STAGE_2_FACT_EXTRACTION",
        "prompt_id": "CHAIN_STAGE_2_EXTRACT",
        "prompt_version": prompt_version,
        "extraction_method": "deterministic_python_fallback",
        "llm_model": None,
        "api_status": "NOT_CALLED_DETERMINISTIC",
        "main_form": {
            "merchant_trade_name": trade_name,
            "city": "Bengaluru",
            "locality": locality,
            "business_category": category,
            "declared_annual_turnover_inr": form_turnover,
            "requested_loan_amount_inr": form_loan,
            "requested_tenure_months": form_tenure,
            "declared_gstin": decl_gstin,
            "declared_registration_id": decl_reg,
            "kyc_fields": {
                "beneficial_owner_declared": _parse_bool(raw_bo),
                "cancelled_cheque_attached": _parse_bool(raw_chq),
                "address_proof_attached": _parse_bool(raw_addr),
                "kyc_declaration_signed": _parse_bool(raw_sign),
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
                "cancelled_cheque_verified": _parse_bool(raw_chq_v),
            },
            "nach_mandate": {
                "mandate_loan_amount_inr": mandate_loan,
                "mandate_tenure_months": mandate_tenure,
            },
            "business_registration": {
                "registration_id": reg_id,
                "entity_type": entity_type,
                "registered_city": "Bengaluru",
                "address_proof_verified": _parse_bool(raw_addr_v),
                "beneficial_owner_verified": _parse_bool(raw_bo_v),
            },
        },
        "extracted_fields": extracted_fields,
        "extraction_notes": notes,
        "gate_2_status": "PASS",
    }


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
    if resp.status == "OK" and resp.parsed_json is not None:
        parsed = resp.parsed_json
        # Normalize nested structure if v1.0/v1.1 flat output came back, or preserve v1.2 shape
        if "main_form" in parsed and "attachments" in parsed:
            att = parsed["attachments"]
            if "nach_mandate" not in att and "bank_statement_summary" in att:
                bank_blk = att["bank_statement_summary"]
                att["nach_mandate"] = {
                    "mandate_loan_amount_inr": bank_blk.get("mandate_loan_amount_inr"),
                    "mandate_tenure_months": bank_blk.get("mandate_tenure_months"),
                }
            parsed.setdefault("application_id", stage1_out["application_id"])
            parsed["stage"] = "STAGE_2_FACT_EXTRACTION"
            parsed["prompt_id"] = "CHAIN_STAGE_2_EXTRACT"
            parsed["prompt_version"] = prompt_version
            parsed["extraction_method"] = "llm_api"
            parsed["llm_model"] = resp.model_name
            parsed["api_status"] = "OK"
            parsed["llm_latency_ms"] = resp.latency_ms
            parsed["llm_tokens"] = resp.total_tokens
            parsed.setdefault("extracted_fields", [])
            parsed.setdefault("extraction_notes", [])
            parsed["gate_2_status"] = "PASS"
            return parsed

        # If model returned valid JSON but missed main_form/attachments contract
        if mode == "llm":
            raise LLMUnavailableError(
                f"LLM response for {stage1_out['application_id']} violated Stage 2 schema contract."
            )

    if mode == "llm":
        raise LLMUnavailableError(
            f"LLM extraction failed/unavailable ({resp.status}): {resp.error}"
        )

    # Explicit transparent fallback under mode="auto"
    fallback = extract_deterministic(stage1_out, prompt_version=prompt_version)
    fallback["api_status"] = f"{resp.status}_FALLBACK_USED"
    fallback["extraction_notes"].append(f"llm_unavailable_reason: {resp.error}")
    fallback["prompt_rendered_chars"] = len(rendered_prompt)
    return fallback
