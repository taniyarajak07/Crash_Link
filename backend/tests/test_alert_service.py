"""Exercise the Track B router with real SQLAlchemy sessions and no outbound SMS."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.services import alert_service as sms
from app.track_b.demo_db import Alert, Incident
from app.track_b_demo import create_app

URL = "/api/incidents/INC-1042/alerts"
COMPACT = {"mode": "LOW_BANDWIDTH_SMS_FALLBACK"}
TO = "+12025550111"
SENDER = "+12025550110"


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.config = Settings(
            _env_file=None,
            twilio_account_sid="AC" + "0" * 32,
            twilio_auth_token="test-token",
            twilio_from_number=SENDER,
            twilio_trial=True,
            alert_cooldown_seconds=30,
            demo_sms_to="",
        )
        self.enterContext(patch.object(sms, "settings", self.config))
        self.http = self.enterContext(patch.object(httpx.HTTPTransport, "handle_request"))
        self.http.return_value = httpx.Response(201, json={"sid": "SM123", "status": "queued"})
        self.app = create_app(sms_to=TO)
        self.client = self.enterContext(
            TestClient(self.app, headers={"X-Demo-Key": "demo-coordinator"})
        )

    def post(self, data=None, url=URL):
        response = self.client.post(url, json=data)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn(TO, response.text)
        self.assertNotIn("test-token", response.text)
        return response.json()["alerts"]

    def test_trial_request_and_history(self):
        self.config.twilio_from_number = ""
        alerts = self.post()
        self.assertEqual(alerts[0]["status"], "trial_accepted")
        self.assertEqual(alerts[0]["provider_template"], "sms_internal_alerts")
        self.assertIn("DEMO ONLY", alerts[0]["body"])
        request = self.http.call_args.args[0]
        self.assertEqual(request.url.host, "api.twilio.com")
        self.assertTrue(request.headers["Authorization"].startswith("Basic "))
        self.assertEqual(parse_qs(request.content.decode()), {
            "To": [TO], "Body": ["sms_internal_alerts"]
        })
        self.assertEqual(self.client.get(URL).json()["alerts"], alerts)
        self.http.assert_called_once()

    def test_compact_trial_saves_exact_mock_without_substitution(self):
        row = self.post(COMPACT)[0]
        self.assertEqual(row["status"], "mock_logged")
        self.assertEqual(row["mock_reason"], "trial_requires_template")
        self.assertIn("DEMO ONLY INC-1042 CRITICAL lat=13.00670 lng=80.22060", row["body"])
        self.assertLessEqual(len(row["body"]), 160)
        with self.app.state.sessions() as db:
            self.assertEqual(db.scalar(select(Alert)).payload, {
                "To": TO, "From": SENDER, "Body": row["body"]
            })
        self.http.assert_not_called()

    def test_custom_body_and_changed_severity(self):
        self.config.twilio_trial = False
        self.post({})
        compact = self.post(COMPACT)[-1]
        self.assertEqual(compact["status"], "twilio_accepted")
        request = self.http.call_args.args[0]
        self.assertEqual(parse_qs(request.content.decode()), {
            "To": [TO], "From": [SENDER], "Body": [compact["body"]]
        })
        with self.app.state.sessions.begin() as db:
            db.get(Incident, "INC-1042").severity_level = "HIGH"
        self.assertIn("HIGH", self.post(COMPACT)[-1]["body"])
        self.assertEqual(self.http.call_count, 3)

    def test_identical_retry_and_exact_expiry(self):
        with patch.object(sms, "time", return_value=100) as clock:
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(self.post, [{}] * 4))
            self.assertTrue(all(rows == results[0] for rows in results))
            clock.return_value = 129.99
            self.assertEqual(self.post(), results[0])
            self.http.assert_called_once()
            clock.return_value = 130
            self.assertEqual([row["created_at"] for row in self.post()], [100, 130])
            self.assertEqual(self.http.call_count, 2)

    def test_recipient_consent_normalization_and_incident_scope(self):
        with self.app.state.sessions.begin() as db:
            contacts = [
                {"id": "A", "to": TO, "consent": True},
                {"id": "B", "to": "+1 (202) 555-0111", "consent": True},
                {"id": "C", "to": "+12025550112", "consent": False},
            ]
            for incident_id in ("INC-1042", "INC-1039"):
                db.get(Incident, incident_id).contacts = contacts
        for incident_id in ("INC-1042", "INC-1039"):
            rows = self.post(url=f"/api/incidents/{incident_id}/alerts")
            self.assertEqual([row["contact_id"] for row in rows], ["A"])
        self.assertEqual(self.http.call_count, 2)

    def test_missing_credentials_and_fixtures_stay_offline(self):
        self.assertEqual(self.post(url=URL.replace("1042", "1039"))[0]["mock_reason"], "fixture")
        self.config.twilio_trial = False
        self.config.twilio_from_number = ""
        self.assertEqual(self.post(COMPACT)[0]["mock_reason"], "missing_sender")
        self.config.twilio_auth_token = ""
        self.assertEqual(self.post()[-1]["mock_reason"], "missing_credentials")
        self.http.assert_not_called()

    def test_compact_extreme_coordinates_and_long_id(self):
        identifier = "I" * 64
        with self.app.state.sessions.begin() as db:
            db.add(Incident(
                id=identifier, status="active", occurred_at="2026-01-01T00:00:00Z",
                countdown_ends=0, lat=-90, lng=-180, severity_level="CRITICAL",
                contacts=[{"id": "A", "to": TO, "consent": True}], share_blood_group=False,
            ))
        body = self.post(COMPACT, URL.replace("INC-1042", identifier))[0]["body"]
        self.assertEqual(body, f"DEMO ONLY {identifier} CRITICAL lat=-90.00000 lng=-180.00000")
        self.assertLessEqual(len(body), 160)
        self.http.assert_not_called()

    def test_failure_is_logged_once_and_next_recipient_still_runs(self):
        with self.app.state.sessions.begin() as db:
            incident = db.get(Incident, "INC-1042")
            incident.contacts = [
                *incident.contacts, {"id": "B", "to": "+12025550112", "consent": True}
            ]
        self.http.side_effect = [httpx.ReadTimeout("timeout"), self.http.return_value]
        rows = self.post()
        self.assertEqual([row["status"] for row in rows], ["mock_logged", "trial_accepted"])
        self.assertEqual(rows[0]["mock_reason"], "provider_error")
        self.assertEqual(self.post(), rows)
        self.assertEqual(self.http.call_count, 2)

    def test_bad_responses_do_not_claim_delivery(self):
        self.config.alert_cooldown_seconds = 0
        for response in (
            httpx.Response(403), httpx.Response(503), httpx.Response(200, text="invalid"),
            httpx.Response(201, json={"sid": "SM123", "status": "failed"}),
            httpx.Response(201, json={}),
        ):
            self.http.return_value = response
            self.assertEqual(self.post()[-1]["status"], "mock_logged")
        self.assertEqual(self.http.call_count, 5)

    def test_guardrails(self):
        for data in ({"mode": "other"}, {"to": TO}, {"body": "Override"}):
            self.assertEqual(self.client.post(URL, json=data).status_code, 422)
        self.assertEqual(self.client.post(URL, headers={"X-Demo-Key": "wrong"}).status_code, 403)
        self.assertEqual(self.client.post(URL.replace("1042", "WAIT")).status_code, 409)
        self.assertEqual(self.client.get(URL.replace("1042", "unknown")).status_code, 404)
        self.http.assert_not_called()
