"""Stage 1: Privacy-First PII Scrubbing & Validation Gate for PaySphere.

Detects and masks sensitive personal identifiers before any data can leave the
local process to an external LLM provider, while preserving non-sensitive
business metrics and identifiers required for underwriting cross-checks.

Important Limitation:
Regex-based detection alone cannot guarantee 100% PII removal on arbitrary
unstructured text or unexpected personal fields. This module explicitly logs
applied redactions, enforces post-scrub Gate 1 checks, and documents residual
regex boundaries.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple


class PIIGateError(ValueError):
    """Raised when Stage 1 scrubbing fails verification or leaves residual PII."""


# Email addresses (including subdomains, plus-addressing, and mailto prefixes)
EMAIL_PATTERN = re.compile(
    r"(?:mailto:)?[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    re.IGNORECASE,
)

# Phone numbers across Indian & international formats (+91-90000-10001, +91 9876543210,
# 080-23456789, (080) 2345 6789, or labeled/standalone 10-digit Indian mobiles).
# Carefully avoids matching INR currency values (e.g., INR 10,400,000) or Udyam/GST IDs.
PHONE_PATTERN = re.compile(
    r"(?:"
    r"(?:\+91|0091)[-\s.]?\d{4,5}[-\s.]?\d{4,6}"
    r"|\(\d{2,5}\)[-\s.]?\d{3,5}[-\s.]?\d{4,5}"
    r"|\b0\d{2,4}[-\s.]\d{6,8}"
    r"|\b[6-9]\d{4}[-\s.]?\d{5}"
    r")\b"
)

# PAN-like identifiers (5 uppercase letters + 4 digits + 1 letter; also matches synthetic SYNTH0001X)
PAN_PATTERN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")

# Aadhaar-like 12-digit identifiers (spaced, hyphenated, or contiguous, starting 2-9 or synth 1-9)
AADHAAR_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[\s-]\d{4}[\s-]\d{4}|[2-9]\d{11})(?!\d)")

# UPI handles (e.g., merchant@okaxis, user.name@ybl)
UPI_PATTERN = re.compile(
    r"\b[A-Za-z0-9.\-_]{2,}@(?:okaxis|okicici|oksbi|okhdfcbank|ybl|paytm|upi|ibl|axl)\b",
    re.IGNORECASE,
)

# Unmasked raw bank account numbers (9-18 digits preceded by account keywords; keeps XXXX-4101 safe)
UNMASKED_ACCOUNT_PATTERN = re.compile(
    r"(?i)((?:account(?:\s*(?:no|num|number))?|a/c(?:\s*no)?)\s*[:#-]?\s*)\b\d{9,18}\b"
)

# IFSC codes (4 uppercase letters + 0 + 6 alphanumeric characters)
IFSC_PATTERN = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")

# Labeled personal fields whose right-hand value should always be scrubbed
PERSONAL_LABEL_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    (
        "owner_names_redacted",
        re.compile(
            r"(?im)^((?:Applicant\s+Contact\s+Name|Owner\s+Name|Proprietor\s+Name|Director\s+Name|"
            r"Authorized\s+Signatory|Contact\s+Person|Applicant\s+Name)\s*:\s*)(.+)$"
        ),
        r"\1[REDACTED_APPLICANT_NAME]",
    ),
    (
        "emails_redacted",
        re.compile(r"(?im)^((?:Applicant\s+Email|Contact\s+Email|Personal\s+Email|Email)\s*:\s*)(.+)$"),
        r"\1[REDACTED_EMAIL]",
    ),
    (
        "phones_redacted",
        re.compile(r"(?im)^((?:Applicant\s+Phone|Contact\s+Phone|Mobile(?:\s+No)?|Phone)\s*:\s*)(.+)$"),
        r"\1[REDACTED_PHONE]",
    ),
    (
        "tax_refs_redacted",
        re.compile(r"(?im)^((?:Applicant\s+Tax\s+Ref(?:\s*\(Mask\))?|Personal\s+PAN|Aadhaar(?:\s+No)?)\s*:\s*)(.+)$"),
        r"\1[REDACTED_TAX_REF]",
    ),
]

EXPECTED_SECTIONS: List[Tuple[str, str]] = [
    ("MAIN_APPLICATION_FORM", "[SECTION 1: MAIN APPLICATION FORM]"),
    ("GST_CERTIFICATE", "[SECTION 2: ATTACHMENT — GST CERTIFICATE]"),
    ("BANK_STATEMENT_SUMMARY", "[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]"),
    ("BUSINESS_REGISTRATION_DOCUMENT", "[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]"),
]


def detect_sections(text: str) -> List[str]:
    """Return list of canonical packet section names present in document text."""
    return [name for name, marker in EXPECTED_SECTIONS if marker in text]


def scrub_pii(raw_text: str, application_id: str, require_all_sections: bool = True) -> Dict[str, Any]:
    """Scrub personal identifiers from raw onboarding text and verify Gate 1."""
    if not raw_text or not raw_text.strip():
        raise PIIGateError(f"Gate 1 failed for {application_id}: input document text is empty.")

    alias_match = re.search(r"Synthetic Merchant Alias\s*:\s*(.+)", raw_text)
    merchant_alias = alias_match.group(1).strip() if alias_match else f"SYNTH-{application_id}"

    redactions: Dict[str, int] = {
        "owner_names_redacted": 0,
        "emails_redacted": 0,
        "phones_redacted": 0,
        "tax_refs_redacted": 0,
        "upi_ids_redacted": 0,
        "bank_accounts_redacted": 0,
        "ifsc_redacted": 0,
    }

    scrubbed_lines: List[str] = []
    for line in raw_text.splitlines():
        labeled_matched = False
        for stat_key, pat, repl in PERSONAL_LABEL_PATTERNS:
            if pat.match(line):
                line = pat.sub(repl, line)
                redactions[stat_key] += 1
                labeled_matched = True
                break

        if not labeled_matched:
            line, upi_n = UPI_PATTERN.subn("[REDACTED_UPI]", line)
            line, email_n = EMAIL_PATTERN.subn("[REDACTED_EMAIL]", line)
            line, phone_n = PHONE_PATTERN.subn("[REDACTED_PHONE]", line)
            line, pan_n = PAN_PATTERN.subn("[REDACTED_PAN]", line)
            line, aadhaar_n = AADHAAR_PATTERN.subn("[REDACTED_AADHAAR]", line)
            line, acct_n = UNMASKED_ACCOUNT_PATTERN.subn(r"\1[REDACTED_ACCOUNT]", line)
            line, ifsc_n = IFSC_PATTERN.subn("[REDACTED_IFSC]", line)

            redactions["upi_ids_redacted"] += upi_n
            redactions["emails_redacted"] += email_n
            redactions["phones_redacted"] += phone_n
            redactions["tax_refs_redacted"] += pan_n + aadhaar_n
            redactions["bank_accounts_redacted"] += acct_n
            redactions["ifsc_redacted"] += ifsc_n

        scrubbed_lines.append(line)

    sanitized_text = "\n".join(scrubbed_lines) + "\n"
    sections_detected = detect_sections(sanitized_text)
    missing_sections = [name for name, _ in EXPECTED_SECTIONS if name not in sections_detected]

    stage1_out: Dict[str, Any] = {
        "application_id": application_id,
        "stage": "STAGE_1_INGESTION_AND_PII_SCRUB",
        "merchant_alias": merchant_alias,
        "scrubbing_verified": True,
        "redactions_applied": redactions,
        "total_redactions": sum(redactions.values()),
        "sections_detected": sections_detected,
        "missing_sections": missing_sections,
        "sanitized_document_text": sanitized_text,
        "regex_limitation_note": (
            "Regex scrubbing enforces known PII patterns and labels; free-text names "
            "or unrecognized sensitive formats require enterprise DLP/NER before production use."
        ),
        "gate_1_status": "PASS",
    }
    verify_pii_gate(stage1_out, require_all_sections=require_all_sections)
    return stage1_out


def verify_pii_gate(stage1_out: Dict[str, Any], require_all_sections: bool = True) -> None:
    """Validation Gate 1: block downstream processing if any residual PII or missing section is detected."""
    text = stage1_out.get("sanitized_document_text", "")
    if not stage1_out.get("scrubbing_verified"):
        raise PIIGateError("Gate 1 failed: scrubbing_verified is False.")

    residual_checks = [
        ("email", EMAIL_PATTERN),
        ("phone", PHONE_PATTERN),
        ("PAN", PAN_PATTERN),
        ("Aadhaar", AADHAAR_PATTERN),
        ("UPI", UPI_PATTERN),
        ("unmasked_account", UNMASKED_ACCOUNT_PATTERN),
        ("IFSC", IFSC_PATTERN),
    ]
    leaks = [label for label, pat in residual_checks if pat.search(text)]
    if leaks:
        raise PIIGateError(
            f"Gate 1 failed: residual unredacted PII detected ({', '.join(leaks)}). "
            "External LLM transmission blocked."
        )

    if require_all_sections and len(stage1_out.get("sections_detected", [])) < 4:
        missing = stage1_out.get("missing_sections", [])
        raise PIIGateError(
            f"Gate 1 failed: packet missing required section(s): {missing}"
        )
