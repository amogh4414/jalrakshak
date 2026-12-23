"""Post-screening integration using fitted models and an isolated SQLite file."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from jalrakshak.public_app import create_public_app
from jalrakshak.training import REPORTS
from jalrakshak.workspace import Store
from test_mvp import request_for
from test_platform import ORIGIN, PASSWORD, WRITE


class InvestigationTests(unittest.TestCase):
    def test_complaint_through_verified_work_and_referral(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            path = Path(directory) / "investigations.sqlite"
            store = Store(path)
            with patch("jalrakshak.workspace.SCHEMA", ""):
                store.initialize()
            for user, role in (("admin", "admin"), ("operator", "operator"), ("outsider", "operator"),
                               ("reporter", "village"), ("other-reporter", "village")):
                store.add_user(user, PASSWORD, role)

            with TestClient(create_public_app(path), base_url=ORIGIN) as client:
                def call(method, route, headers, body=None, expected=200):
                    args = {"json": body} if body is not None else {}
                    response = client.request(method, "/api/v1/" + route, headers=headers, **args)
                    self.assertEqual(response.status_code, expected, response.text)
                    return response.json() if response.content else None

                def login(user, native=True):
                    data = call("POST", "mobile/login" if native else "login", WRITE,
                                {"user_id": user, "password": PASSWORD})
                    return {**WRITE, "Authorization": "Bearer " + data["access_token"]} if native else WRITE

                admin = login("admin", native=False)
                operator = login("operator")
                outsider = login("outsider")
                reporter = login("reporter")
                other = login("other-reporter")
                complaint = call("POST", "village/complaints", reporter, {
                    "village_name": "River Ward", "location_details": "School Street", "affected_area": "North",
                    "description": "Residents reported cloudy water at the school tap.",
                }, 201)
                cid = complaint["id"]
                citizen = f"village/complaints/{cid}"
                linked = f"admin/complaints/{cid}"
                call("GET", citizen, other, expected=404)
                call("POST", linked + "/review", admin, {"decision": "approve"})
                self.assertEqual(call("GET", citizen, reporter)["workflow_status"], "complaint_verified")
                job = call("POST", linked + "/create-job", admin, {}, 201)["job"]["id"]
                call("POST", "admin/assignments", admin, {"job_id": job, "user_id": "operator"}, 204)
                operator["X-Jalrakshak-Job"] = outsider["X-Jalrakshak-Job"] = job
                route = "operator/report"
                call("GET", route, outsider, expected=403)
                call("POST", route, operator, {}, 409)
                status = call("GET", "operator/investigation-status", operator)
                self.assertEqual(status["investigation_status"], "investigation_assigned")
                hello = call("POST", "analyst", operator, {"mode": "question", "question": "Hi!"})
                self.assertEqual(hello["sections"][0]["id"], "greeting")
                hello = call("POST", "analyst", operator, {"mode": "question", "question": "hi", "sample": {}})
                self.assertEqual(hello["sample_ids"], [])


                demo = pd.read_csv(REPORTS / "demo_samples.csv", float_precision="round_trip")
                samples = [request_for(row.rename({"sample_id": "row_id"})) for _, row in demo.iterrows()]
                result = call("POST", "screen", operator, samples[0])
                for model in ("regression", "classification", "anomaly", "cluster"):
                    self.assertEqual(result[model]["status"], "ok")
                draft = call("POST", route, operator, {"observations": "Sample taken at the school tap."})
                self.assertIsNone(draft["evidence"]["analysis"])
                version = {"version": 1}
                rid = draft["report_id"]
                review = f"admin/reports/{rid}"
                call("POST", route + "/submit", operator, version)
                call("POST", route + "/submit", operator, version)
                call("PATCH", route, operator, version, 409)
                call("POST", review + "/decisions", operator, {**version, "decision": "approve"}, 403)
                call("POST", f"admin/jobs/{job}/publish-summary", admin, {"summary_text": "Review pending."}, 409)
                self.assertEqual(call("GET", "admin/reports", admin)["reports"][0]["report_id"], rid)
                call("POST", review + "/decisions", admin, {**version, "decision": "review"})
                self.assertEqual(call("GET", citizen, reporter)["workflow_status"], "under_administrative_review")
                reason = {"justification": "Confirm the sampling location and document the collection conditions."}

                def decide(action):
                    return client.post("/api/v1/" + review + "/decisions", headers=admin,
                                       json={**version, **reason, "decision": action})

                with ThreadPoolExecutor(max_workers=2) as pool:
                    replies = list(pool.map(decide, ("return_for_revision", "request_testing")))
                self.assertEqual(sorted(reply.status_code for reply in replies), [200, 409])
                call("POST", "screen", operator, samples[1])
                analysis = call("POST", "analyst", operator, {"mode": "investigation"})
                self.assertEqual(analysis["fallback_reason"], "gemini_not_configured")
                self.assertEqual(len(analysis["sample_ids"]), 2)
                revised = call("POST", route, operator, version)
                self.assertEqual(revised["version"], 2)
                self.assertEqual(len(revised["versions"][0]["evidence"]["samples"]), 1)
                self.assertEqual(len(revised["evidence"]["samples"]), 2)
                self.assertIsNotNone(revised["evidence"]["analysis"])
                version = {"version": 2}
                call("PATCH", route, operator, {**version, "recommendations": "Confirm through lab testing."})
                call("POST", route + "/submit", operator, version)
                call("GET", review + "/export", admin, expected=409)
                call("POST", review + "/decisions", admin, {**version, **reason, "decision": "approve"})
                self.assertIsNone(call("GET", citizen, reporter)["corrective_work"])
                work_decision = {
                    **version, **reason, "decision": "corrective_work_required", "confirmed": True,
                    "work_description": "Inspect the school tap and its supply line.",
                    "recommended_action": "Inspect affected section", "responsible_authority": "Local water department",
                    "public_summary": "Corrective inspection has been approved internally.",
                    "priority": "urgent", "target_completion_date": "2027-01-15",
                }
                with ThreadPoolExecutor(max_workers=2) as pool:
                    outcomes = list(pool.map(
                        lambda _: call("POST", review + "/corrective-work", admin, work_decision), range(2)
                    ))
                work = outcomes[0]["work_order"]
                self.assertEqual(work["id"], outcomes[1]["work_order"]["id"])
                self.assertEqual(work["tracking_number"], cid)
                visible = call("GET", citizen, reporter)
                self.assertEqual(visible["id"], cid)
                self.assertEqual(visible["workflow_status"], "work_awaiting_assignment")
                self.assertIn("corrective_work_approved", visible["progress_updates"])
                self.assertNotIn("justification", visible["corrective_work"])
                call("POST", review + "/work-order/status", admin, {
                    **version, **reason, "confirmed": True, "status": "completed",
                    "completion_evidence": "Inspection evidence reference 1234",
                }, 409)

                call("POST", review + "/decisions", admin, {
                    **version, **reason, "decision": "recommend_intervention", "recommended_action": "water_source_inspection",
                })
                prepared = {**version, "confirmed": True, "authority": "municipal_water_department",
                            "evidence_summary": "Screening indicates follow-up inspection is appropriate."}
                referral = call("POST", review + "/referral", admin, prepared)
                self.assertEqual(referral["id"], call("POST", review + "/referral", admin, prepared)["id"])
                self.assertNotIn("referred_to_relevant_authority", call("GET", citizen, reporter)["progress_updates"])
                for value in ("submitted_through_verified_channel", "acknowledged", "action_pending"):
                    call("POST", review + "/referral/status", admin, {
                        **version, "confirmed": True, "status": value, "channel": "Official registry",
                        "evidence_reference": "Registry receipt from the isolated test fixture",
                    })
                self.assertIn("referred_to_relevant_authority", call("GET", citizen, reporter)["progress_updates"])
                export = call("GET", review + "/export", admin)
                self.assertEqual(export["version"], 2)
                self.assertIn("cannot certify", export["evidence"]["limitations"][0])
                call("POST", review + "/decisions", admin, {
                    **version, **reason, "decision": "publish",
                    "summary_text": "Laboratory verification and inspection are recommended.",
                })
                self.assertIsNotNone(call("GET", citizen, reporter)["published_summary"])
                call("POST", review + "/decisions", admin, {**version, **reason, "decision": "resolve"}, 409)
                for value, field in (("assigned", "remarks"), ("in_progress", "remarks"),
                                     ("completed", "completion_evidence"), ("completion_verified", "verification_details")):
                    call("POST", review + "/work-order/status", admin, {
                        **version, **reason, "confirmed": True, "status": value,
                        field: "Supporting field record reference 1234",
                    })
                call("POST", review + "/decisions", admin, {**version, **reason, "decision": "resolve"})
                visible = call("GET", citizen, reporter)
                self.assertEqual(visible["workflow_status"], "complaint_resolved")
                self.assertNotIn("completion_evidence", visible["corrective_work"])

            with TestClient(create_public_app(path), base_url=ORIGIN) as restarted:
                response = restarted.get("/api/v1/" + citizen, headers=reporter)
                self.assertEqual(response.json()["workflow_status"], "complaint_resolved")
            with store.db() as conn:
                self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM investigation_work_orders").fetchone()[0], 1)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0], 1)

    def test_laboratory_and_no_work_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "no-work.sqlite"
            store = Store(path)
            store.initialize()
            for user, role in (("admin", "admin"), ("operator", "operator"), ("reporter", "village")):
                store.add_user(user, PASSWORD, role)
            complaint = store.create_complaint("reporter", "River Ward", "West tap", "West",
                                               "A sample was collected after a resident concern.")
            cid = complaint["id"]
            store.review_complaint(cid, "admin", "approve")
            job, _, _, _ = store.create_job_from_complaint(cid, "admin", operator_id="operator")
            operator = {**WRITE, "X-Jalrakshak-Job": job["id"]}
            demo = pd.read_csv(REPORTS / "demo_samples.csv", float_precision="round_trip")
            sample = request_for(demo.iloc[0].rename({"sample_id": "row_id"}))
            with TestClient(create_public_app(path), base_url=ORIGIN) as client:
                for user, headers in (("admin", None), ("operator", operator)):
                    login = client.post("/api/v1/mobile/login" if headers else "/api/v1/login",
                                        headers=WRITE, json={"user_id": user, "password": PASSWORD})
                    self.assertEqual(login.status_code, 200, login.text)
                    if headers:
                        headers["Authorization"] = "Bearer " + login.json()["access_token"]
                self.assertEqual(client.post("/api/v1/screen", headers=operator, json=sample).status_code, 200)
                route = "/api/v1/operator/report"
                report = client.post(route, headers=operator, json={}).json()
                review = f"/api/v1/admin/reports/{report['report_id']}"
                self.assertEqual(client.post(route + "/submit", headers=operator, json={"version": 1}).status_code, 200)
                testing = client.post(review + "/corrective-work", headers=WRITE, json={
                    "version": 1, "decision": "additional_laboratory_testing_required", "confirmed": True,
                    "justification": "Request confirmatory testing due to the initial sampling conditions.",
                })
                self.assertEqual(testing.status_code, 200, testing.text)
                self.assertEqual(store.get_complaint_for_village(cid, "reporter")["workflow_status"],
                                 "additional_testing_requested")
                self.assertEqual(client.post(route, headers=operator, json={"version": 1}).json()["version"], 2)
                self.assertEqual(client.post(route + "/submit", headers=operator, json={"version": 2}).status_code, 200)
                self.assertEqual(store.get_complaint_for_village(cid, "reporter")["workflow_status"], "report_submitted")
                self.assertEqual(client.post(review + "/decisions", headers=WRITE, json={
                    "version": 2, "decision": "approve", "justification": "Reviewed both screening and repeat sample notes.",
                }).status_code, 200)
                no_work = client.post(review + "/corrective-work", headers=WRITE, json={
                    "version": 2, "decision": "no_corrective_work_required", "confirmed": True,
                    "justification": "The inspection record does not support corrective work at this location.",
                    "public_summary": "No corrective work is recommended following the review.",
                })
                self.assertEqual(no_work.status_code, 200, no_work.text)
                self.assertIsNone(no_work.json()["work_order"])
                public = store.get_complaint_for_village(cid, "reporter")
                self.assertEqual(public["id"], cid)
                self.assertEqual(public["workflow_status"], "no_corrective_work_recommended")
                self.assertEqual(public["corrective_work"]["summary"], "No corrective work is recommended following the review.")
