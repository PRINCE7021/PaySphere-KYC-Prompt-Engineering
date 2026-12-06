"""Unit tests for Stage 1 PII scrubbing & Gate 1 enforcement (`src/pii_scrubber.py`)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from pii_scrubber import PIIGateError, scrub_pii, verify_pii_gate  # noqa: E402


SAMPLE_RAW = """Synthetic Merchant Alias : SYNTH-TEST-001
[SECTION 1: MAIN APPLICATION FORM]
Applicant Contact Name   : Ramesh Sharma
Applicant Email          : ramesh.sharma+kyc@gmail.com
Applicant Phone          : +91-98765-43210
Applicant Tax Ref (Mask) : ABCDE1234F
Director Name            : Priya Nair
Mobile                   : 9876543210
Merchant Trade Name      : Kaveri Foods
Declared Annual Turnover : INR 10,400,000
Declared GSTIN           : 29SYNTH0001D1ZN
Declared Registration ID : UDYAM-KA-BLR-2021-1017
Inline Contact Note      : Reach 080-23456789, UPI ramesh@okaxis, Aadhaar 2345 6789 0123, Account No: 123456789012, IFSC HDFC0001234

[SECTION 2: ATTACHMENT — GST CERTIFICATE]
Certificate GSTIN        : 29SYNTH0001D1ZN

[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]
Bank Reference           : HDFC Bank (Acct XXXX-4101)

[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]
Registration ID          : UDYAM-KA-BLR-2021-1017
"""


class TestPIIScrubber(unittest.TestCase):
    def test_masks_alternative_pii_and_preserves_business_fields(self) -> None:
        out = scrub_pii(SAMPLE_RAW, "APP_TEST")
        san = out["sanitized_document_text"]

        self.assertEqual(out["gate_1_status"], "PASS")
        self.assertNotIn("ramesh.sharma", san)
        self.assertNotIn("98765", san)
        self.assertNotIn("ABCDE1234F", san)
        self.assertNotIn("2345 6789 0123", san)
        self.assertNotIn("123456789012", san)
        self.assertNotIn("HDFC0001234", san)
        self.assertNotIn("ramesh@okaxis", san)
        self.assertNotIn("080-23456789", san)
        self.assertNotIn("Priya Nair", san)

        # Business fields & masked account refs remain intact
        self.assertIn("Kaveri Foods", san)
        self.assertIn("INR 10,400,000", san)
        self.assertIn("29SYNTH0001D1ZN", san)
        self.assertIn("UDYAM-KA-BLR-2021-1017", san)
        self.assertIn("XXXX-4101", san)

    def test_gate_1_blocks_residual_pii_leak(self) -> None:
        bad_payload = {
            "scrubbing_verified": True,
            "sections_detected": [
                "MAIN_APPLICATION_FORM",
                "GST_CERTIFICATE",
                "BANK_STATEMENT_SUMMARY",
                "BUSINESS_REGISTRATION_DOCUMENT",
            ],
            "sanitized_document_text": "Unredacted PAN ABCDE1234F leaked here",
        }
        with self.assertRaises(PIIGateError):
            verify_pii_gate(bad_payload)

    def test_gate_1_blocks_missing_sections(self) -> None:
        incomplete_doc = "[SECTION 1: MAIN APPLICATION FORM]\nMerchant Trade Name : Test\n"
        with self.assertRaises(PIIGateError):
            scrub_pii(incomplete_doc, "APP_INCOMPLETE", require_all_sections=True)

    def test_all_50_synthetic_applications_pass_stage_1(self) -> None:
        apps_dir = REPO_ROOT / "data" / "synthetic_applications"
        files = sorted(apps_dir.glob("APP_*.txt"))
        self.assertEqual(len(files), 50)
        for fp in files:
            res = scrub_pii(fp.read_text(encoding="utf-8"), fp.stem)
            self.assertEqual(res["gate_1_status"], "PASS")
            self.assertGreaterEqual(res["total_redactions"], 4)


if __name__ == "__main__":
    unittest.main()
