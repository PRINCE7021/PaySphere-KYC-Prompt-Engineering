"""Integration tests for the 4-stage pipeline (`src/pipeline.py`) and `src/viva_demo.py`."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from pipeline import APPS_DIR, process_single_application, run_batch  # noqa: E402
from viva_demo import apply_dynamic_tolerance, run_demo_case  # noqa: E402


class TestPipelineIntegration(unittest.TestCase):
    def test_clean_and_defective_cases_end_to_end(self) -> None:
        for aid, expected_verdict in (
            ("APP_001", "ALL_CHECKS_PASSED"),
            ("APP_002", "FLAGGED_AND_INCOMPLETE"),
            ("APP_003", "FLAGGED_DISCREPANCY"),
            ("APP_004", "FLAGGED_DISCREPANCY"),
            ("APP_018", "INCOMPLETE_KYC"),
            ("APP_035", "INCOMPLETE_KYC"),
        ):
            raw = (APPS_DIR / f"{aid}.txt").read_text(encoding="utf-8")
            res = process_single_application(raw, aid, prompt_version="v1.2", mode="deterministic")
            self.assertEqual(res["stage_3"]["overall_verification_status"], expected_verdict)
            self.assertEqual(res["stage_4"]["approval_status"], "PENDING_OFFICER_SIGN_OFF")
            self.assertTrue(res["stage_4"]["ai_decision_prohibited"])
            self.assertEqual(res["stage_2"]["extraction_method"], "deterministic_python_fallback")

    def test_full_50_packet_batch_and_hitl_lock(self) -> None:
        results = run_batch(prompt_version="v1.2", write_outputs=False, mode="deterministic")
        self.assertEqual(len(results), 50)
        passed = sum(1 for r in results if r["stage_3"]["overall_verification_status"] == "ALL_CHECKS_PASSED")
        self.assertEqual(passed, 32)
        self.assertTrue(all(r["stage_4"]["approval_status"] == "PENDING_OFFICER_SIGN_OFF" for r in results))

    def test_viva_demo_tolerance_preserves_tenure_and_id_strictness(self) -> None:
        raw3 = (APPS_DIR / "APP_003.txt").read_text(encoding="utf-8")
        res3 = process_single_application(raw3, "APP_003", prompt_version="v1.2", mode="deterministic")
        relaxed = apply_dynamic_tolerance(res3["stage_3"], 20.0)
        self.assertEqual(relaxed["cross_document_checks"]["loan_amount"]["status"], "MATCH_WITHIN_20%_TOLERANCE")
        self.assertEqual(relaxed["cross_document_checks"]["loan_tenure"]["status"], "DISCREPANCY_FLAGGED")

        # Smoke test CLI execution function
        run_demo_case("APP_002", tolerance_pct=5.0, show_scrubbed_text=False, mode="deterministic")


if __name__ == "__main__":
    unittest.main()
