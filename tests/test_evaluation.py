"""Integration tests for benchmark evaluator (`src/evaluate_benchmark.py`) and outputs."""

from __future__ import annotations

import csv
import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from evaluate_benchmark import evaluate_all  # noqa: E402


class TestEvaluationSuite(unittest.TestCase):
    def test_evaluate_all_outputs_and_honest_api_separation(self) -> None:
        metrics = evaluate_all(mode="auto")
        self.assertEqual(metrics["total_cases"], 50)
        self.assertEqual(metrics["clean_cases"], 32)
        self.assertEqual(metrics["flagged_or_incomplete_cases"], 18)

        # Verify expected outputs exist
        out_dir = REPO_ROOT / "outputs"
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
            self.assertTrue((out_dir / fname).exists(), f"Missing output {fname}")

        # Verify 30-case scored CSV rows & version scores
        with (out_dir / "scored_30_cases.csv").open(encoding="utf-8") as fh:
            scored_rows = list(csv.DictReader(fh))
        self.assertEqual(len(scored_rows), 30)
        self.assertEqual(metrics["version_comparison_30_cases"]["v1.0"]["scored_30_counts"]["Wrong"], 1)
        self.assertEqual(metrics["version_comparison_30_cases"]["v1.1"]["scored_30_counts"]["Wrong"], 0)
        self.assertEqual(metrics["version_comparison_30_cases"]["v1.2"]["scored_30_counts"]["Correct"], 30)

        # Verify 10-run LLM reliability CSV never fabricates results when API key is missing
        with (out_dir / "reliability_10_runs.csv").open(encoding="utf-8") as fh:
            rel_rows = list(csv.DictReader(fh))
        self.assertEqual(len(rel_rows), 10)
        if metrics["llm_10_run_reliability"]["llm_api_10_run_status"] == "NOT_EXECUTED_API_UNAVAILABLE":
            self.assertTrue(all(r["status"] == "NOT_EXECUTED_API_UNAVAILABLE" for r in rel_rows))


if __name__ == "__main__":
    unittest.main()
