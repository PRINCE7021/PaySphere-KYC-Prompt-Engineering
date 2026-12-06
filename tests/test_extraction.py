"""Unit tests for Prompt Library loading, LLM client, and Stage 2 extraction."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from fact_extraction import extract_facts  # noqa: E402
from llm_client import (  # noqa: E402
    LLMClient,
    LLMConfig,
    LLMUnavailableError,
    PromptLibraryLoader,
    extract_json_from_text,
)
from pii_scrubber import scrub_pii  # noqa: E402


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

    def test_mocked_llm_api_json_extraction(self) -> None:
        raw = (REPO_ROOT / "data/synthetic_applications/APP_001.txt").read_text(encoding="utf-8")
        s1 = scrub_pii(raw, "APP_001")
        mocked_body = {
            "application_id": "APP_001",
            "main_form": {
                "merchant_trade_name": "Kaveri Foods",
                "city": "Bengaluru",
                "locality": "Indiranagar",
                "business_category": "Retail Grocery & Kirana",
                "declared_annual_turnover_inr": 10400000,
                "requested_loan_amount_inr": 700000,
                "requested_tenure_months": 12,
                "declared_gstin": "29SYNTH0001D1ZN",
                "declared_registration_id": "UDYAM-KA-BLR-2021-1017",
                "kyc_fields": {
                    "beneficial_owner_declared": True,
                    "cancelled_cheque_attached": True,
                    "address_proof_attached": True,
                    "kyc_declaration_signed": True,
                },
            },
            "attachments": {
                "gst_certificate": {"gstin": "29SYNTH0001D1ZN", "gst_reported_turnover_inr": 10400000, "gst_status": "ACTIVE"},
                "bank_statement_summary": {"verified_annual_credit_inr": 10400000, "mandate_loan_amount_inr": 700000, "mandate_tenure_months": 12, "cancelled_cheque_verified": True},
                "business_registration": {"registration_id": "UDYAM-KA-BLR-2021-1017", "entity_type": "Sole Proprietorship", "registered_city": "Bengaluru", "address_proof_verified": True, "beneficial_owner_verified": True},
            },
        }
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
        self.assertEqual(out["attachments"]["nach_mandate"]["mandate_loan_amount_inr"], 700000)

    def test_extract_json_from_text_handles_fences(self) -> None:
        self.assertEqual(extract_json_from_text('```json\n{"a": 1}\n```'), {"a": 1})


if __name__ == "__main__":
    unittest.main()
