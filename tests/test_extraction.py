"""Unit tests for Prompt Library loading, LLM client, and Stage 2 extraction."""

from __future__ import annotations

import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from fact_extraction import extract_deterministic, extract_facts  # noqa: E402
from llm_client import (  # noqa: E402
    LLMClient,
    LLMConfig,
    LLMUnavailableError,
    PromptLibraryLoader,
    extract_json_from_text,
)
from pii_scrubber import scrub_pii  # noqa: E402
from validation import ValidationGateError, run_completeness_and_consistency  # noqa: E402


class TestExtractionAndPromptLoader(unittest.TestCase):
    def test_prompt_library_loads_all_versions_and_renders(self) -> None:
        loader = PromptLibraryLoader()
        prompts = loader.list_prompts()
        for expected in (
            ("CHAIN_STAGE_2_EXTRACT", "v1.0"),
            ("CHAIN_STAGE_2_EXTRACT", "v1.1"),
            ("CHAIN_STAGE_2_EXTRACT", "v1.2"),
            ("CHAIN_STAGE_3A_COMPLETENESS", "v1.2"),
            ("CHAIN_STAGE_3B_CROSS_DOC_COMPARE", "v1.2"),
            ("CHAIN_STAGE_4_OFFICER_SUMMARY", "v1.2"),
            ("UNIFIED_AUDIT_PROMPT", "v1.2"),
            ("APPLICANT_INFO_EXTRACTION", "v1.2"),
            ("GST_INFO_EXTRACTION", "v1.2"),
            ("BANK_STATEMENT_EXTRACTION", "v1.2"),
            ("NACH_MANDATE_EXTRACTION", "v1.2"),
            ("BUSINESS_REGISTRATION_EXTRACTION", "v1.2"),
        ):
            self.assertIn(expected, prompts)

        rendered = loader.render_prompt(
            "CHAIN_STAGE_2_EXTRACT",
            version="v1.2",
            APPLICATION_ID="APP_001",
            MERCHANT_ALIAS="SYNTH-MERCH-BLR-001",
            SANITIZED_DOCUMENT_TEXT="BODY",
        )
        self.assertIn("APP_001", rendered)
        self.assertIn("SYNTH-MERCH-BLR-001", rendered)
        self.assertNotIn("[APPLICATION_ID]", rendered)

    def test_llm_client_unconfigured_returns_unavailable(self) -> None:
        cfg = LLMConfig(
            role="fast",
            provider="openai_compatible",
            api_key="your_fast_model_api_key_here",
            base_url="https://api.openai.com/v1",
            model_name="gpt-4o-mini",
        )
        client = LLMClient(config=cfg)
        self.assertFalse(client.is_available())
        resp = client.complete_json("Return {}")
        self.assertFalse(resp.available)
        self.assertEqual(resp.status, "API_UNAVAILABLE")

    def test_mode_llm_raises_when_unavailable_and_auto_falls_back(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_018.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_018")
        unavail_client = LLMClient(
            config=LLMConfig("fast", "openai_compatible", "", "https://api.openai.com/v1", "gpt-4o-mini")
        )
        with self.assertRaises(LLMUnavailableError):
            extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=unavail_client)

        auto_out = extract_facts(s1, prompt_version="v1.2", mode="auto", llm_client=unavail_client)
        self.assertEqual(auto_out["extraction_method"], "deterministic_python_fallback")
        self.assertEqual(auto_out["api_status"], "API_UNAVAILABLE_FALLBACK_USED")
        # Negative constraint: missing tenure must remain None (null), never 0
        self.assertIsNone(auto_out["main_form"]["requested_tenure_months"])
        self.assertTrue(len(auto_out["extracted_fields"]) >= 10)

    def test_v1_0_coerces_null_to_zero_while_v1_1_and_v1_2_preserve_null(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_018.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_018")
        out_v10 = extract_facts(s1, prompt_version="v1.0", mode="deterministic")
        out_v11 = extract_facts(s1, prompt_version="v1.1", mode="deterministic")
        out_v12 = extract_facts(s1, prompt_version="v1.2", mode="deterministic")
        self.assertEqual(out_v10["main_form"]["requested_tenure_months"], 0)
        self.assertIsNone(out_v11["main_form"]["requested_tenure_months"])
        self.assertIsNone(out_v12["main_form"]["requested_tenure_months"])

    def _build_valid_llm_payload(self, app_id: str = "APP_001") -> dict:
        raw = (REPO_ROOT / f"data/synthetic_applications/{app_id}.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, app_id)
        det = extract_deterministic(s1, prompt_version="v1.2")
        return {
            "application_id": app_id,
            "main_form": copy.deepcopy(det["main_form"]),
            "attachments": copy.deepcopy(det["attachments"]),
            "extracted_fields": [
                {
                    "field_name": item["field_name"],
                    "value": item["value"],
                    "source_document": item["source_document"],
                    "source_evidence": item["source_evidence"],
                    "extraction_status": item["extraction_status"],
                    "confidence": 0.99,
                }
                for item in det["extracted_fields"]
            ],
        }

    def test_mocked_llm_api_json_extraction_with_grounded_provenance(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_001.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_001")
        mocked_body = self._build_valid_llm_payload("APP_001")

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": f"```json\n{json.dumps(mocked_body)}\n```"}}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 200, "total_tokens": 700},
        }
        cfg = LLMConfig("fast", "openai_compatible", "sk-test-1234567890", "https://api.openai.com/v1", "gpt-4o-mini")
        client = LLMClient(config=cfg)
        with patch("llm_client.requests.post", return_value=mock_resp):
            out = extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=client)
        self.assertEqual(out["extraction_method"], "llm_api")
        self.assertEqual(out["api_status"], "OK")
        self.assertEqual(out["llm_tokens"], 700)
        self.assertEqual(out["gate_2_status"], "PASS")
        self.assertEqual(out["provenance_audit"]["status"], "PASS_ALL_GROUNDED")
        self.assertTrue(all(item["evidence_verified"] for item in out["extracted_fields"]))
        self.assertEqual(out["attachments"]["nach_mandate"]["mandate_loan_amount_inr"], 700000)

    def test_llm_missing_provenance_or_incomplete_schema_is_rejected(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_001.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_001")
        cfg = LLMConfig("fast", "openai_compatible", "sk-test-1234567890", "https://api.openai.com/v1", "gpt-4o-mini")
        client = LLMClient(config=cfg)

        # Case 1: Missing extracted_fields provenance entirely
        no_prov = self._build_valid_llm_payload("APP_001")
        del no_prov["extracted_fields"]
        resp_no_prov = MagicMock()
        resp_no_prov.status_code = 200
        resp_no_prov.json.return_value = {"choices": [{"message": {"content": json.dumps(no_prov)}}]}
        with patch("llm_client.requests.post", return_value=resp_no_prov):
            with self.assertRaises(ValidationGateError):
                extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=client)
            auto_fb = extract_facts(s1, prompt_version="v1.2", mode="auto", llm_client=client)
            self.assertEqual(auto_fb["extraction_method"], "deterministic_python_fallback")
            self.assertEqual(auto_fb["api_status"], "INVALID_LLM_STAGE2_FALLBACK_USED")

        # Case 2: Incomplete attachment block (missing nach_mandate)
        no_nach = self._build_valid_llm_payload("APP_001")
        del no_nach["attachments"]["nach_mandate"]
        resp_no_nach = MagicMock()
        resp_no_nach.status_code = 200
        resp_no_nach.json.return_value = {"choices": [{"message": {"content": json.dumps(no_nach)}}]}
        with patch("llm_client.requests.post", return_value=resp_no_nach):
            with self.assertRaises(ValidationGateError):
                extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=client)

    def test_llm_unsupported_evidence_downgrades_field_to_unverifiable(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_001.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_001")
        hallucinated = self._build_valid_llm_payload("APP_001")
        hallucinated["main_form"]["declared_annual_turnover_inr"] = 99999999
        for item in hallucinated["extracted_fields"]:
            if item["field_name"] == "main_form.declared_annual_turnover_inr":
                item["value"] = 99999999
                item["source_evidence"] = "Declared Annual Turnover : INR 99,999,999"

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(hallucinated)}}]}
        cfg = LLMConfig("fast", "openai_compatible", "sk-test-1234567890", "https://api.openai.com/v1", "gpt-4o-mini")
        client = LLMClient(config=cfg)

        with patch("llm_client.requests.post", return_value=mock_resp):
            out = extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=client)

        self.assertEqual(out["api_status"], "OK_WITH_UNVERIFIABLE_FIELDS")
        self.assertIsNone(out["main_form"]["declared_annual_turnover_inr"])
        prov = next(p for p in out["extracted_fields"] if p["field_name"] == "main_form.declared_annual_turnover_inr")
        self.assertEqual(prov["extraction_status"], "UNVERIFIABLE")
        self.assertEqual(prov["confidence"], 0.0)
        self.assertFalse(prov["evidence_verified"])

        # Stage 3 automatically refuses to treat the ungrounded number as valid
        s3 = run_completeness_and_consistency(out, prompt_version="v1.2")
        self.assertIn("main_form.declared_annual_turnover_inr", s3["completeness_check"]["missing_fields"])
        self.assertEqual(s3["cross_document_checks"]["annual_turnover"]["status"], "UNVERIFIABLE_MISSING_DATA")

    def test_cross_field_or_meaningless_evidence_rejected_safely(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_002.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_002")
        bad_cite = self._build_valid_llm_payload("APP_002")
        # Claim cancelled_cheque_attached is True by citing Beneficial Owner line!
        bad_cite["main_form"]["kyc_fields"]["cancelled_cheque_attached"] = True
        for item in bad_cite["extracted_fields"]:
            if item["field_name"] == "main_form.kyc_fields.cancelled_cheque_attached":
                item["value"] = True
                item["extraction_status"] = "EXTRACTED"
                item["source_evidence"] = "Beneficial Owner Declared: YES"
            elif item["field_name"] == "main_form.merchant_trade_name":
                # Claim present field is [ABSENT_FROM_DOCUMENT]
                item["value"] = None
                item["extraction_status"] = "MISSING"
                item["source_evidence"] = "Merchant Trade Name : [ABSENT_FROM_DOCUMENT]"
        bad_cite["main_form"]["merchant_trade_name"] = None

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(bad_cite)}}]}
        cfg = LLMConfig("fast", "openai_compatible", "sk-test-1234567890", "https://api.openai.com/v1", "gpt-4o-mini")
        client = LLMClient(config=cfg)
        with patch("llm_client.requests.post", return_value=mock_resp):
            out = extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=client)

        self.assertEqual(out["api_status"], "OK_WITH_UNVERIFIABLE_FIELDS")
        self.assertIsNone(out["main_form"]["kyc_fields"]["cancelled_cheque_attached"])
        prov_chq = next(p for p in out["extracted_fields"] if p["field_name"] == "main_form.kyc_fields.cancelled_cheque_attached")
        prov_name = next(p for p in out["extracted_fields"] if p["field_name"] == "main_form.merchant_trade_name")
        self.assertEqual(prov_chq["extraction_status"], "UNVERIFIABLE")
        self.assertFalse(prov_chq["evidence_verified"])
        self.assertEqual(prov_name["extraction_status"], "UNVERIFIABLE")
        self.assertFalse(prov_name["evidence_verified"])

    def test_malformed_api_envelope_or_non_json_does_not_crash(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_001.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_001")
        cfg = LLMConfig("fast", "openai_compatible", "sk-test-1234567890", "https://api.openai.com/v1", "gpt-4o-mini")
        client = LLMClient(config=cfg)

        # Case A: HTTP 200 with unexpected JSON envelope (missing 'choices')
        bad_env = MagicMock()
        bad_env.status_code = 200
        bad_env.text = '{"error": "unexpected_gateway_payload"}'
        bad_env.json.return_value = {"error": "unexpected_gateway_payload"}
        with patch("llm_client.requests.post", return_value=bad_env):
            resp = client.complete_json("Return JSON")
            self.assertEqual(resp.status, "INVALID_JSON")
            with self.assertRaises(LLMUnavailableError):
                extract_facts(s1, prompt_version="v1.2", mode="llm", llm_client=client)
            auto_fb = extract_facts(s1, prompt_version="v1.2", mode="auto", llm_client=client)
            self.assertEqual(auto_fb["extraction_method"], "deterministic_python_fallback")
            self.assertEqual(auto_fb["api_status"], "INVALID_JSON_FALLBACK_USED")

        # Case B: HTTP 200 with top-level JSON array instead of dict
        self.assertIsNone(extract_json_from_text("[1, 2, 3]"))

    def test_extract_json_from_text_handles_fences(self) -> None:
        self.assertEqual(extract_json_from_text('```json\n{"a": 1}\n```'), {"a": 1})


if __name__ == "__main__":
    unittest.main()
