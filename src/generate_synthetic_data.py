"""Generate 50 strictly synthetic merchant onboarding applications for PaySphere (Bengaluru).

Produces both structured JSON (`data/synthetic_applications/APP_XXX.json`) and
human-readable multi-document text (`data/synthetic_applications/APP_XXX.txt`),
plus `data/ground_truth_manifest.json` documenting every injected discrepancy and
missing KYC field across the 50 cases.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List
import random
from faker import Faker


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
APPS_DIR = DATA_DIR / "synthetic_applications"
MANIFEST_PATH = DATA_DIR / "ground_truth_manifest.json"

BENGALURU_LOCALITIES = [
    "Indiranagar",
    "Koramangala",
    "Whitefield",
    "Jayanagar",
    "HSR Layout",
    "Malleshwaram",
    "Electronic City",
    "BTM Layout",
    "JP Nagar",
    "Rajajinagar",
    "Yelahanka",
    "Marathahalli",
]

BUSINESS_CATEGORIES = [
    "Retail Grocery & Kirana",
    "Cloud Kitchen & QSR",
    "Electronics Sales & Repair",
    "Apparel & Textile Trading",
    "Pharmacy & Wellness",
    "B2B Packaging & Logistics",
    "Specialty Coffee & Bakery",
    "Hardware & Electrical Supply",
]

ENTITY_TYPES = [
    "Sole Proprietorship",
    "Partnership Firm",
    "Private Limited",
    "LLP",
]

TRADE_PREFIXES = [
    "Kaveri", "Nandi", "Deccan", "Malnad", "Sahyadri", "Vijaya", "Cauvery",
    "Bengaluru", "GardenCity", "Silicon", "Metro", "Apex", "Namma", "Horizon",
    "Swadeshi", "Bharath", "Lotus", "Crescent", "Summit", "Prime",
]

TRADE_SUFFIXES = [
    "Mart", "Traders", "Enterprises", "Foods", "Solutions", "Retail",
    "Distributors", "Bazaar", "Stores", "Supply Co", "Ventures", "Hub",
]

# Exactly 18 defective cases out of 50 (36.0%), spanning Cases 1-30 (13 defective)
# and Cases 31-50 (5 defective).
# Error tags:
#   - turnover_mismatch: Main Form declared turnover differs from Bank Statement verified credit
#   - loan_amount_mismatch: Main Form requested loan amount differs from Bank Mandate amount
#   - tenure_mismatch: Main Form requested tenure differs from Bank Mandate tenure
#   - gstin_mismatch: Main Form GSTIN differs from GST Certificate GSTIN
#   - reg_id_mismatch: Main Form registration ID differs from Business Registration Doc ID
#   - missing_cancelled_cheque: cancelled_cheque_attached is false / missing
#   - missing_address_proof: address_proof_attached / verified is false / missing
#   - missing_beneficial_owner: beneficial_owner_declared is false / missing
#   - null_turnover_field: declared_annual_turnover_inr omitted (blank/null) on Main Form
#   - null_tenure_field: requested_tenure_months omitted (blank/null) on Main Form
ERROR_PLAN: Dict[int, List[str]] = {
    # Tricky Case 1 (used in live ChatGPT & DeepSeek runs)
    2: ["turnover_mismatch", "missing_cancelled_cheque"],
    # Tricky Case 2 (used in live ChatGPT & DeepSeek runs)
    3: ["loan_amount_mismatch", "tenure_mismatch"],
    # Tricky Case 3 (used in live ChatGPT & DeepSeek runs)
    4: ["reg_id_mismatch", "turnover_mismatch"],
    # Remaining defective cases in first 30 (scored audit set)
    7: ["turnover_mismatch"],
    9: ["missing_address_proof", "turnover_mismatch"],
    11: ["loan_amount_mismatch"],
    13: ["turnover_mismatch", "missing_beneficial_owner"],
    15: ["gstin_mismatch"],
    18: ["null_tenure_field"],
    20: ["missing_cancelled_cheque", "missing_address_proof"],
    22: ["turnover_mismatch"],
    25: ["tenure_mismatch"],
    28: ["reg_id_mismatch", "loan_amount_mismatch"],
    # Defective cases in 31-50
    31: ["turnover_mismatch"],
    35: ["null_turnover_field", "missing_cancelled_cheque"],
    39: ["loan_amount_mismatch", "turnover_mismatch"],
    43: ["gstin_mismatch"],
    47: ["turnover_mismatch", "tenure_mismatch"],
}


def make_synthetic_gstin(idx: int) -> str:
    """Create a clearly synthetic Karnataka (29) GSTIN-shaped identifier."""
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    c1 = letters[(idx * 3) % len(letters)]
    c2 = letters[(idx * 7 + 5) % len(letters)]
    return f"29SYNTH{idx:04d}{c1}1Z{c2}"


def make_synthetic_reg_id(idx: int, year: int) -> str:
    """Create a clearly synthetic Udyam/Karnataka registration identifier."""
    return f"UDYAM-KA-BLR-{year}-{1000 + idx * 17}"


def format_inr(value: Any) -> str:
    """Render an integer INR value or explicit MISSING marker for raw text."""
    if value is None:
        return "[NOT PROVIDED]"
    return f"INR {value:,}"


def render_application_text(app: Dict[str, Any]) -> str:
    """Render a realistic 4-section merchant onboarding packet in readable text."""
    mf = app["main_form"]
    raw_contact = app["raw_synthetic_contact"]
    gst = app["attachments"]["gst_certificate"]
    bank = app["attachments"]["bank_statement_summary"]
    reg = app["attachments"]["business_registration"]

    def fmt_bool(val: Any) -> str:
        if val is None:
            return "[NOT PROVIDED]"
        return "YES" if val else "NO"

    def fmt_tenure(val: Any) -> str:
        if val is None:
            return "[NOT PROVIDED]"
        return f"{val} months"

    lines = [
        f"====================================================================",
        f"PAYSPHERE MERCHANT ONBOARDING & LOAN PACKET — {app['application_id']}",
        f"Synthetic Merchant Alias : {app['merchant_alias']}",
        f"Submission Date          : {app['submission_date']}",
        f"City / Hub               : Bengaluru, Karnataka",
        f"====================================================================",
        "",
        "[SECTION 1: MAIN APPLICATION FORM]",
        f"Applicant Contact Name   : {raw_contact['owner_name']}",
        f"Applicant Email          : {raw_contact['email']}",
        f"Applicant Phone          : {raw_contact['phone']}",
        f"Applicant Tax Ref (Mask) : {raw_contact['masked_pan']}",
        f"Merchant Trade Name      : {mf['merchant_trade_name']}",
        f"Business Locality        : {mf['locality']}, {mf['city']}",
        f"Business Category        : {mf['business_category']}",
        f"Declared Annual Turnover : {format_inr(mf['declared_annual_turnover_inr'])}",
        f"Requested Loan Amount    : {format_inr(mf['requested_loan_amount_inr'])}",
        f"Requested Loan Tenure    : {fmt_tenure(mf['requested_tenure_months'])}",
        f"Declared GSTIN           : {mf['declared_gstin'] or '[NOT PROVIDED]'}",
        f"Declared Registration ID : {mf['declared_registration_id'] or '[NOT PROVIDED]'}",
        f"Beneficial Owner Declared: {fmt_bool(mf['kyc_fields']['beneficial_owner_declared'])}",
        f"Cancelled Cheque Attached: {fmt_bool(mf['kyc_fields']['cancelled_cheque_attached'])}",
        f"Address Proof Attached   : {fmt_bool(mf['kyc_fields']['address_proof_attached'])}",
        f"KYC Declaration Signed   : {fmt_bool(mf['kyc_fields']['kyc_declaration_signed'])}",
        "",
        "[SECTION 2: ATTACHMENT — GST CERTIFICATE]",
        f"Certificate GSTIN        : {gst['gstin']}",
        f"Legal Trade Name         : {gst['legal_business_name']}",
        f"GST Reported Turnover    : {format_inr(gst['gst_reported_turnover_inr'])}",
        f"Registration Status      : {gst['gst_status']}",
        "",
        "[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]",
        f"Bank Reference           : {bank['bank_name']} (Acct {bank['masked_account']})",
        f"12M Verified Credits     : {format_inr(bank['verified_annual_credit_inr'])}",
        f"Mandate Loan Amount      : {format_inr(bank['mandate_loan_amount_inr'])}",
        f"Mandate Loan Tenure      : {fmt_tenure(bank['mandate_tenure_months'])}",
        f"Cancelled Cheque Verified: {fmt_bool(bank['cancelled_cheque_verified'])}",
        "",
        "[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]",
        f"Registration ID          : {reg['registration_id']}",
        f"Entity Type              : {reg['entity_type']}",
        f"Registered City          : {reg['registered_city']} ({reg['registered_locality']})",
        f"Address Proof Verified   : {fmt_bool(reg['address_proof_verified'])}",
        f"Beneficial Owner Verified: {fmt_bool(reg['beneficial_owner_verified'])}",
        "====================================================================",
    ]
    return "\n".join(lines) + "\n"


def generate_dataset() -> None:
    """Generate 50 synthetic applications and the ground-truth manifest."""
    Faker.seed(42)
    rng = random.Random(42)
    fake = Faker("en_IN")

    APPS_DIR.mkdir(parents=True, exist_ok=True)
    for old_file in APPS_DIR.glob("APP_*"):
        old_file.unlink()

    manifest_cases: List[Dict[str, Any]] = []
    banks = ["HDFC Bank (Synth)", "ICICI Bank (Synth)", "Axis Bank (Synth)", "Kotak Mahindra (Synth)", "SBI (Synth)"]

    for idx in range(1, 51):
        app_id = f"APP_{idx:03d}"
        merchant_alias = f"SYNTH-MERCH-BLR-{idx:03d}"
        locality = BENGALURU_LOCALITIES[(idx - 1) % len(BENGALURU_LOCALITIES)]
        category = BUSINESS_CATEGORIES[(idx - 1) % len(BUSINESS_CATEGORIES)]
        entity_type = ENTITY_TYPES[(idx - 1) % len(ENTITY_TYPES)]
        trade_name = f"{TRADE_PREFIXES[(idx - 1) % len(TRADE_PREFIXES)]} {TRADE_SUFFIXES[(idx * 3) % len(TRADE_SUFFIXES)]}"

        # Deterministic synthetic financials (all round numbers for unambiguous auditing)
        base_turnover = rng.randrange(24, 140, 2) * 100000  # INR 24L to 1.38Cr
        base_loan = rng.randrange(4, 30, 1) * 100000        # INR 4L to 29L
        base_tenure = rng.choice([12, 18, 24, 36, 48])
        gstin = make_synthetic_gstin(idx)
        reg_year = rng.choice([2019, 2020, 2021, 2022, 2023])
        reg_id = make_synthetic_reg_id(idx, reg_year)

        # Synthetic dummy PII for Stage 1 scrubbing demonstration (never real PII)
        synth_first = fake.first_name()
        synth_last = fake.last_name()
        raw_contact = {
            "owner_name": f"{synth_first} {synth_last} (SYNTHETIC)",
            "email": f"synth.merchant{idx:03d}@example.invalid",
            "phone": f"+91-90000-{10000 + idx:05d}",
            "masked_pan": f"SYNTH{idx:04d}X",
        }

        # Clean baseline values
        form_turnover: Any = base_turnover
        bank_turnover = base_turnover
        gst_turnover = base_turnover

        form_loan = base_loan
        mandate_loan = base_loan

        form_tenure: Any = base_tenure
        mandate_tenure = base_tenure

        form_gstin = gstin
        cert_gstin = gstin

        form_reg_id = reg_id
        doc_reg_id = reg_id

        bo_declared: Any = True
        bo_verified: Any = True
        cheque_attached: Any = True
        cheque_verified: Any = True
        addr_attached: Any = True
        addr_verified: Any = True
        kyc_signed = True

        errors = ERROR_PLAN.get(idx, [])
        injected_details: Dict[str, Any] = {}

        if "turnover_mismatch" in errors:
            # Bank verified credits are significantly lower than declared form turnover
            drop_pct = rng.choice([0.22, 0.28, 0.35, 0.40])
            bank_turnover = int(round((base_turnover * (1.0 - drop_pct)) / 10000) * 10000)
            injected_details["turnover_mismatch"] = {
                "form_value": form_turnover,
                "bank_statement_value": bank_turnover,
                "variance_inr": bank_turnover - form_turnover,
            }

        if "null_turnover_field" in errors:
            form_turnover = None
            injected_details["null_turnover_field"] = {
                "field": "main_form.declared_annual_turnover_inr",
                "expected_extracted_value": None,
            }

        if "loan_amount_mismatch" in errors:
            delta = rng.choice([-300000, -200000, 400000])
            mandate_loan = max(200000, base_loan + delta)
            if mandate_loan == form_loan:
                mandate_loan += 200000
            injected_details["loan_amount_mismatch"] = {
                "form_value": form_loan,
                "mandate_value": mandate_loan,
                "variance_inr": mandate_loan - form_loan,
            }

        if "tenure_mismatch" in errors:
            alt_tenures = [t for t in [12, 18, 24, 36, 48] if t != base_tenure]
            mandate_tenure = rng.choice(alt_tenures)
            injected_details["tenure_mismatch"] = {
                "form_value": form_tenure,
                "mandate_value": mandate_tenure,
                "variance_months": mandate_tenure - form_tenure,
            }

        if "null_tenure_field" in errors:
            form_tenure = None
            injected_details["null_tenure_field"] = {
                "field": "main_form.requested_tenure_months",
                "expected_extracted_value": None,
            }

        if "gstin_mismatch" in errors:
            # Transposed trailing digits in GST certificate vs main form
            cert_gstin = gstin[:-2] + ("Y9" if not gstin.endswith("Y9") else "K4")
            injected_details["gstin_mismatch"] = {
                "form_value": form_gstin,
                "gst_certificate_value": cert_gstin,
            }

        if "reg_id_mismatch" in errors:
            # Transposed last two digits in Business Registration document
            last_two = reg_id[-2:]
            swapped = last_two[::-1] if last_two[0] != last_two[1] else "99"
            doc_reg_id = reg_id[:-2] + swapped
            injected_details["reg_id_mismatch"] = {
                "form_value": form_reg_id,
                "business_registration_value": doc_reg_id,
            }

        if "missing_cancelled_cheque" in errors:
            cheque_attached = False
            cheque_verified = False
            injected_details["missing_cancelled_cheque"] = {
                "field": "cancelled_cheque_attached",
                "value": False,
            }

        if "missing_address_proof" in errors:
            addr_attached = False
            addr_verified = False
            injected_details["missing_address_proof"] = {
                "field": "address_proof_attached",
                "value": False,
            }

        if "missing_beneficial_owner" in errors:
            bo_declared = None
            bo_verified = False
            injected_details["missing_beneficial_owner"] = {
                "field": "beneficial_owner_declared",
                "value": None,
            }

        app_record: Dict[str, Any] = {
            "application_id": app_id,
            "merchant_alias": merchant_alias,
            "submission_date": f"2026-11-{(idx % 28) + 1:02d}",
            "raw_synthetic_contact": raw_contact,
            "main_form": {
                "merchant_trade_name": trade_name,
                "city": "Bengaluru",
                "locality": locality,
                "business_category": category,
                "declared_annual_turnover_inr": form_turnover,
                "requested_loan_amount_inr": form_loan,
                "requested_tenure_months": form_tenure,
                "declared_gstin": form_gstin,
                "declared_registration_id": form_reg_id,
                "kyc_fields": {
                    "beneficial_owner_declared": bo_declared,
                    "cancelled_cheque_attached": cheque_attached,
                    "address_proof_attached": addr_attached,
                    "kyc_declaration_signed": kyc_signed,
                },
            },
            "attachments": {
                "gst_certificate": {
                    "gstin": cert_gstin,
                    "legal_business_name": trade_name,
                    "gst_reported_turnover_inr": gst_turnover,
                    "gst_status": "ACTIVE",
                },
                "bank_statement_summary": {
                    "bank_name": banks[(idx - 1) % len(banks)],
                    "masked_account": f"XXXX-{4100 + idx}",
                    "verified_annual_credit_inr": bank_turnover,
                    "mandate_loan_amount_inr": mandate_loan,
                    "mandate_tenure_months": mandate_tenure,
                    "cancelled_cheque_verified": cheque_verified,
                },
                "business_registration": {
                    "registration_id": doc_reg_id,
                    "entity_type": entity_type,
                    "registered_city": "Bengaluru",
                    "registered_locality": locality,
                    "address_proof_verified": addr_verified,
                    "beneficial_owner_verified": bo_verified,
                },
            },
        }

        json_path = APPS_DIR / f"{app_id}.json"
        txt_path = APPS_DIR / f"{app_id}.txt"
        json_path.write_text(json.dumps(app_record, indent=2), encoding="utf-8")
        txt_path.write_text(render_application_text(app_record), encoding="utf-8")

        manifest_cases.append(
            {
                "application_id": app_id,
                "merchant_alias": merchant_alias,
                "merchant_trade_name": trade_name,
                "has_injected_error": len(errors) > 0,
                "error_tags": errors,
                "injected_details": injected_details,
                "expected_figures": {
                    "form_turnover_inr": form_turnover,
                    "bank_turnover_inr": bank_turnover,
                    "form_loan_amount_inr": form_loan,
                    "mandate_loan_amount_inr": mandate_loan,
                    "form_tenure_months": form_tenure,
                    "mandate_tenure_months": mandate_tenure,
                    "form_gstin": form_gstin,
                    "cert_gstin": cert_gstin,
                    "form_registration_id": form_reg_id,
                    "doc_registration_id": doc_reg_id,
                },
            }
        )

    manifest = {
        "dataset_name": "PaySphere Synthetic Merchant Onboarding Dataset (Case Study 67 - Variant B)",
        "city": "Bengaluru",
        "total_applications": len(manifest_cases),
        "clean_applications": sum(1 for c in manifest_cases if not c["has_injected_error"]),
        "defective_applications": sum(1 for c in manifest_cases if c["has_injected_error"]),
        "cases": manifest_cases,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"Generated {manifest['total_applications']} synthetic applications "
        f"({manifest['clean_applications']} clean, {manifest['defective_applications']} defective) "
        f"in {APPS_DIR}"
    )


if __name__ == "__main__":
    generate_dataset()
