"""Exercise the Analyst against fitted local models and a mocked Gemini transport."""
import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pandas as pd
from fastapi.testclient import TestClient

from jalrakshak import gemini_analyst
from jalrakshak.member4_api import create_app
from jalrakshak.training import REPORTS
from test_mvp import request_for


def fake_provider(text='{"sections":["anomaly","performance"]}', actions=("generateContent",)):
    return SimpleNamespace(models=SimpleNamespace(
        get=AsyncMock(return_value=SimpleNamespace(supported_actions=actions)),
        generate_content=AsyncMock(return_value=SimpleNamespace(text=text))), aclose=AsyncMock())


class AnalystTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        demo = pd.read_csv(REPORTS / "demo_samples.csv", float_precision="round_trip")
        cls.samples = [request_for(row.rename({"sample_id": "row_id"})) for _, row in demo.iterrows()]

    def test_all_modes_use_genuine_results_without_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), TestClient(create_app()) as client:
            cases = (
                ({"mode": "sample", "sample": self.samples[1]}, "anomaly"),
                ({"mode": "question", "sample": self.samples[1], "question": "What does the cluster profile mean?"}, "profile"),
                ({"mode": "disagreement", "sample": self.samples[1]}, "disagreement"),
                ({"mode": "batch", "samples": self.samples}, "batch"),
                ({"mode": "lab_report", "sample": self.samples[1]}, "followup"),
            )
            for payload, expected in cases:
                with self.subTest(mode=payload["mode"]):
                    response = client.post("/api/v1/analyst", json=payload)
                    self.assertEqual(response.status_code, 200, response.text)
                    result = response.json()
                    self.assertEqual(result["source"], "deterministic")
                    self.assertEqual(result["fallback_reason"], "gemini_not_configured")
                    self.assertIn(expected, {section["id"] for section in result["sections"]})
                    self.assertIn("cannot certify drinking water", result["limitation"])
            result = client.post("/api/v1/analyst", json=cases[2][0]).json()
            self.assertIn("Only the anomaly detector flagged", result["sections"][0]["text"])
            batch = client.post("/api/v1/analyst", json=cases[3][0]).json()
            self.assertIn("Screened 2 samples", batch["sections"][0]["text"])
            unknown = client.post("/api/v1/analyst", json={
                "mode": "question", "sample": self.samples[1], "question": "What is the local mayor's name?",
            }).json()
            self.assertEqual(unknown["sections"][0]["id"], "insufficient_evidence")

    def test_verified_model_selects_only_backend_evidence(self):
        sdk = fake_provider()
        key = "test-key-value-not-a-real-secret"
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": key, "GEMINI_ANALYST_MODEL": ""}),
            patch.object(gemini_analyst.GeminiAnalyst, "_start", return_value=sdk),
            TestClient(create_app()) as client,
        ):
            response = client.post("/api/v1/analyst", json={
                "mode": "question", "sample": self.samples[1], "question": "Why unusual? " + key,
            })
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()
            self.assertEqual(result["source"], "gemini")
            self.assertEqual(result["model"], gemini_analyst.DEFAULT_MODEL)
            self.assertEqual([item["id"] for item in result["sections"]], ["anomaly", "performance"])
            self.assertIn("flagged as unusual", result["sections"][0]["text"])
            self.assertNotIn(key, response.text)
            request = sdk.models.generate_content.call_args.kwargs
            self.assertNotIn(key, request["contents"])
            self.assertNotIn(self.samples[1]["sample_id"], request["contents"])
            facts = json.loads(request["contents"])["facts"]
            self.assertEqual(facts["samples"][0]["measurements"]["ph"], self.samples[1]["ph"])
            self.assertTrue(facts["samples"][0]["screening"]["anomaly"]["flag"])
            self.assertIn("classification", facts["evaluation"])
        sdk.models.get.assert_awaited_once_with(model=gemini_analyst.DEFAULT_MODEL)
        sdk.aclose.assert_awaited_once()

    def test_failures_keep_deterministic_evidence_and_core_inference(self):
        async def delayed(**_):
            await asyncio.sleep(1)

        unexpected = fake_provider('{"sections":["unknown"],"claim":"CERTIFIED"}')
        unsupported = fake_provider(actions=[])
        timeout = fake_provider()
        timeout.models.generate_content.side_effect = delayed
        failure = fake_provider()
        failure.models.generate_content.side_effect = RuntimeError("secret provider details")
        for sdk, reason in (
            (unexpected, "gemini_invalid_selection"), (unsupported, "gemini_model_unavailable"),
            (timeout, "gemini_timeout"), (failure, "gemini_unavailable"),
        ):
            with (
                self.subTest(reason=reason),
                patch.dict(os.environ, {"GEMINI_API_KEY": "unused-test-key"}),
                patch.object(gemini_analyst, "TIMEOUT_SECONDS", 0.05),
                patch.object(gemini_analyst.GeminiAnalyst, "_start", return_value=sdk),
                TestClient(create_app()) as client,
            ):
                response = client.post("/api/v1/analyst", json={"mode": "lab_report", "sample": self.samples[1]})
                self.assertEqual(response.status_code, 200, response.text)
                result = response.json()
                self.assertEqual(result["source"], "deterministic")
                self.assertEqual(result["fallback_reason"], reason)
                self.assertNotIn("CERTIFIED", response.text)
                self.assertNotIn("secret provider details", response.text)
                self.assertEqual(client.post("/api/v1/screen", json=self.samples[0]).status_code, 200)

    def test_rejects_client_supplied_predictions_and_input_overflow(self):
        with TestClient(create_app()) as client:
            route = "/api/v1/analyst"
            for body in (
                {"mode": "sample", "sample": {**self.samples[0], "classification": {"dataset_label": 1}}},
                {"mode": "question", "sample": self.samples[0], "question": "x" * 501},
                {"mode": "batch", "samples": self.samples * 51},
                {"mode": [], "sample": self.samples[0]},
            ):
                with self.subTest(body=list(body)):
                    self.assertEqual(client.post(route, json=body).status_code, 422)
            self.assertEqual(client.post(route, content="x" * 65537).status_code, 413)
            result = client.post(route, json={"mode": "sample", "sample": self.samples[0], "use_gemini": False}).json()
            self.assertEqual(result["fallback_reason"], "gemini_disabled_for_request")
