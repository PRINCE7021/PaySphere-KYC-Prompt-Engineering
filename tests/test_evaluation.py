"""Integration tests for benchmark evaluator (`src/evaluate_benchmark.py`) and outputs."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from evaluate_benchmark import evaluate_all  # noqa: E402


class TestEvaluationSuite(unittest.TestCase):
    def test_evaluate_all_outputs_and_honest_api_separation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_out = Path(tmp)
            metrics = evaluate_all(mode="auto", output_dir=tmp_out)
            self.assertEqual(metrics["total_cases"], 50)
            self.assertEqual(metrics["clean_cases"], 32)
            self.assertEqual(metrics["flagged_or_incomplete_cases"], 18)

            # Verify expected outputs exist in isolated output directory
            for fname in (
                "all_50_summaries.json",
                "completeness_report.csv",
                "completeness_and_failure_report.csv",
                "scored_30_cases.csv",
                "reliability_10_runs.csv",
                "model_comparison.csv",
                "model_comparison_report.md",
                "validation_metrics.json",
            ):
                self.assertTrue((tmp_out / fname).exists(), f"Missing output {fname}")

            # Verify 30-case scored CSV rows clearly label deterministic_python_fallback
            with (tmp_out / "scored_30_cases.csv").open(encoding="utf-8") as fh:
                scored_rows = list(csv.DictReader(fh))
            self.assertEqual(len(scored_rows), 30)
            self.assertTrue(all(r["extraction_method"] == "deterministic_python_fallback" for r in scored_rows))
            self.assertEqual(
                metrics["version_comparison_30_cases"]["v1.2"]["evaluation_channel"],
                "deterministic_python_fallback",
            )
            self.assertEqual(metrics["version_comparison_30_cases"]["v1.0"]["scored_30_counts"]["Wrong"], 1)
            self.assertEqual(metrics["version_comparison_30_cases"]["v1.1"]["scored_30_counts"]["Wrong"], 0)
            self.assertEqual(metrics["version_comparison_30_cases"]["v1.2"]["scored_30_counts"]["Correct"], 30)

            # Verify 10-run LLM reliability CSV never fabricates results when API key is missing
            with (tmp_out / "reliability_10_runs.csv").open(encoding="utf-8") as fh:
                rel_rows = list(csv.DictReader(fh))
            self.assertEqual(len(rel_rows), 10)
            if metrics["llm_10_run_reliability"]["llm_api_10_run_status"] == "NOT_EXECUTED_API_UNAVAILABLE":
                self.assertTrue(all(r["status"] == "NOT_EXECUTED_API_UNAVAILABLE" for r in rel_rows))

            # Verify historical browser runs are counted separately from repeatability & LLM API runs
            self.assertEqual(metrics["deterministic_python_repeatability_app_001"]["runs"], 10)
            self.assertEqual(metrics["historical_manual_browser_runs_count"], 4)

    def test_live_browser_30_case_and_10_run_archives(self) -> None:
        evidence = json.loads((REPO_ROOT / "evidence" / "live_browser_runs.json").read_text(encoding="utf-8"))
        self.assertEqual(evidence["live_browser_30_case_coverage"]["cases_evaluated"], 30)
        self.assertEqual(evidence["live_browser_10_run_reliability_app001"]["fresh_chats_completed"], 10)

        with (REPO_ROOT / "outputs" / "scored_30_cases_live_browser.csv").open(encoding="utf-8") as fh:
            live_30 = list(csv.DictReader(fh))
        self.assertEqual(len(live_30), 30)
        self.assertTrue(all(r["status_match"] == "YES" for r in live_30))
        self.assertTrue(all(r["approval_status"] == "PENDING_OFFICER_SIGN_OFF" for r in live_30))

        with (REPO_ROOT / "outputs" / "browser_reliability_10_runs.csv").open(encoding="utf-8") as fh:
            live_10 = list(csv.DictReader(fh))
        self.assertEqual(len(live_10), 10)
        self.assertTrue(all(r["status"] == "COMPLETED" and r["json_validity"] == "PASS" for r in live_10))

    def test_web_demo_assets_and_bundle(self) -> None:
        for rel in (
            "web/index.html",
            "web/styles.css",
            "web/app.js",
            "web/data/demo_bundle.json",
            "evidence/screenshots/localhost_demo_inspector.png",
            "evidence/screenshots/localhost_demo_analytics.png",
        ):
            self.assertTrue((REPO_ROOT / rel).exists(), f"Missing frontend demo asset {rel}")

        bundle = json.loads((REPO_ROOT / "web" / "data" / "demo_bundle.json").read_text(encoding="utf-8"))
        self.assertEqual(bundle["metrics"]["total_cases"], 50)
        self.assertEqual(len(bundle["applications"]), 50)
        for app in bundle["applications"]:
            self.assertNotIn("@example.invalid", app["stage_1"]["sanitized_document_text"])
            self.assertEqual(len(app["stage_2"]["field_provenance"]), 26)


if __name__ == "__main__":
    unittest.main()
