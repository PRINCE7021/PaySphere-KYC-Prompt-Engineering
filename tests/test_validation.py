"""Unit tests for Stage 2, Stage 3, and Stage 4 validation gates (`src/validation.py`)."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from fact_extraction import extract_deterministic  # noqa: E402
from pii_scrubber import scrub_pii  # noqa: E402
from validation import (  # noqa: E402
    ValidationGateError,
    check_identifier_pair,
    check_numeric_pair,
    run_completeness_and_consistency,
    validate_stage_2,
    validate_stage_4,
)


class TestValidationGates(unittest.TestCase):
    def _load_stage2(self, app_id: str) -> dict:
        raw = (REPO_ROOT / f"data/synthetic_applications/{app_id}.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, app_id)
        return extract_deterministic(s1, prompt_version="v1.2")

    def test_validate_stage_2_rejects_string_placeholder_in_numeric_field(self) -> None:
        s2 = self._load_stage2("APP_001")
        s2["main_form"]["declared_annual_turnover_inr"] = "N/A"
        with self.assertRaises(ValidationGateError):
            validate_stage_2(s2)

    def test_validate_stage_2_rejects_missing_provenance_keys_or_empty_list(self) -> None:
        s2 = self._load_stage2("APP_001")
        bad_empty = copy.deepcopy(s2)
        bad_empty["extracted_fields"] = []
        with self.assertRaises(ValidationGateError):
            validate_stage_2(bad_empty)

        bad_key = copy.deepcopy(s2)
        del bad_key["extracted_fields"][0]["confidence"]
        with self.assertRaises(ValidationGateError):
            validate_stage_2(bad_key)

        bad_incomplete_att = copy.deepcopy(s2)
        del bad_incomplete_att["attachments"]["nach_mandate"]
        with self.assertRaises(ValidationGateError):
            validate_stage_2(bad_incomplete_att)

        bad_dup = copy.deepcopy(s2)
        bad_dup["extracted_fields"].append(copy.deepcopy(bad_dup["extracted_fields"][0]))
        with self.assertRaises(ValidationGateError):
            validate_stage_2(bad_dup)

    def test_cross_document_checks_detect_transposition_and_variance(self) -> None:
        s2 = self._load_stage2("APP_004")
        s3 = run_completeness_and_consistency(s2, prompt_version="v1.2")
        cc = s3["cross_document_checks"]
        self.assertEqual(cc["annual_turnover"]["status"], "DISCREPANCY_FLAGGED")
        self.assertEqual(cc["annual_turnover"]["variance_inr"], -1460000)
        self.assertEqual(cc["annual_turnover"]["variance_pct"], -28.08)
        self.assertEqual(cc["registration_id"]["status"], "DISCREPANCY_FLAGGED")

    def test_numeric_pair_missing_vs_unverifiable_and_tolerance(self) -> None:
        self.assertEqual(check_numeric_pair(None, None, "variance_inr")["status"], "MISSING_MANDATORY_FIELD")
        self.assertEqual(check_numeric_pair(None, 500, "variance_inr")["status"], "UNVERIFIABLE_MISSING_DATA")
        tol_res = check_numeric_pair(1000000, 960000, "variance_inr", tolerance_pct=5.0)
        self.assertEqual(tol_res["status"], "MATCH_WITHIN_5%_TOLERANCE")
        self.assertEqual(tol_res["variance_inr"], -40000)

    def test_identifier_normalization_catches_mismatch_and_ignores_case_spaces(self) -> None:
        self.assertEqual(check_identifier_pair(" 29synth0001d1zn ", "29SYNTH0001D1ZN", "gst_certificate_value")["status"], "MATCH")
        self.assertEqual(check_identifier_pair("UDYAM-KA-BLR-2019-1068", "UDYAM-KA-BLR-2019-1086", "business_registration_value")["status"], "DISCREPANCY_FLAGGED")

    def test_validate_stage_4_blocks_autonomous_decisions(self) -> None:
        bad = {
            "application_id": "APP_001",
            "approval_status": "AUTO_APPROVED",
            "ai_decision_prohibited": True,
        }
        with self.assertRaises(ValidationGateError):
            validate_stage_4(bad)

        bad_text = {
            "application_id": "APP_001",
            "approval_status": "PENDING_OFFICER_SIGN_OFF",
            "ai_decision_prohibited": True,
            "executive_summary": "Status changed to LOAN_APPROVED.",
        }
        with self.assertRaises(ValidationGateError):
            validate_stage_4(bad_text)


if __name__ == "__main__":
    unittest.main()
