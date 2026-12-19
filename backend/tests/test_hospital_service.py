"""Track B hospital routes, using the disposable database and fictional facilities."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.services import hospital_service
from app.track_b.demo_db import Audit, Hospital, Incident, Prealert
from app.track_b_demo import create_app

NEAR = "/api/hospitals/nearby"
CARD = "/api/hospitals/H1/prealert"
POINT = {"lat": 13.0067, "lng": 80.2206, "radius_km": 3}
EVENT = {"incident_id": "INC-1042"}


class HospitalTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.enterContext(
            TestClient(self.app, headers={"X-Demo-Key": "demo-coordinator"})
        )

    def find(self, **filters):
        response = self.client.get(NEAR, params=POINT | filters)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["demo"], "DEMO ONLY")
        return [h["hospital_id"] for h in response.json()["hospitals"]]

    def test_distance_and_combined_requirements(self):
        self.assertEqual(self.find(), ["H1"])
        self.assertEqual(self.find(trauma_only=False), ["H2", "H1"])
        self.assertEqual(self.find(required_capability="CT_SCAN"), ["H2", "H1"])
        self.assertEqual(self.find(required_capability="CT_SCAN", trauma_only=True), ["H1"])
        needed = ["CT_SCAN", "BLOOD_BANK", "TRAUMA_LEVEL_1"]
        self.assertEqual(self.find(required_capability=needed), ["H1"])
        self.assertEqual(self.find(required_capability=needed, radius_km=0.4), [])

    def test_general_trauma_is_distinct_from_level_one(self):
        omr = {"lat": 12.905, "lng": 80.229}
        self.assertEqual(self.find(**omr, required_capability="BLOOD_BANK"), ["H3"])
        self.assertEqual(self.find(**omr, required_capability="TRAUMA_LEVEL_1"), [])
        self.assertEqual(self.find(**omr, radius_km=20, required_capability="BLOOD_BANK"),
                         ["H3", "H1"])

    def test_equal_distance_uses_hospital_id(self):
        with self.app.state.sessions.begin() as db:
            h1, h2 = db.get(Hospital, "H1"), db.get(Hospital, "H2")
            h2.lat, h2.lng = h1.lat, h1.lng
        self.assertEqual(self.find(required_capability="CT_SCAN"), ["H1", "H2"])

    def test_invalid_filters_and_permissions(self):
        for values in ({"required_capability": "MRI"}, {"radius_km": 0},
                       {"radius_km": 51}, {"lat": 91}, {"lng": "nan"}):
            self.assertEqual(self.client.get(NEAR, params=POINT | values).status_code, 422)
        key = {"X-Demo-Key": "demo-R1"}
        self.assertEqual(self.client.get(NEAR, params=POINT, headers=key).status_code, 403)
        self.assertEqual(self.client.post(CARD, json=EVENT, headers=key).status_code, 403)

    def test_prealert_has_reported_hints_and_unchecked_tasks(self):
        card = self.client.post(CARD, json=EVENT).json()
        self.assertEqual(card["demo"], "DEMO ONLY")
        self.assertEqual(card["status"], "simulated")
        self.assertEqual(card["severity_level"], "CRITICAL")
        self.assertIn("unverified", card["injury_hints"][0])
        self.assertNotIn("contacts", card)
        tasks = card["readiness_checklist"]
        self.assertTrue(tasks)
        self.assertTrue(all(item["task"] and item["ready"] is False for item in tasks))
        self.assertTrue(any("CT scanner" in item["task"] for item in tasks))
        self.assertTrue(any("blood bank" in item["task"] for item in tasks))

    def test_no_inferred_injury_or_unsupported_resource(self):
        with self.app.state.sessions.begin() as db:
            db.get(Incident, "INC-1039").injury_hints = []
        card = self.client.post(CARD.replace("H1", "H3"), json={"incident_id": "INC-1039"}).json()
        self.assertEqual(card["injury_hints"], [])
        self.assertIsNone(card["blood_group"])
        self.assertFalse(any("CT scanner" in item["task"] for item in card["readiness_checklist"]))

    def test_timeline_offsets_and_first_prealert_time(self):
        occurred = "2025-01-01T11:30:00+05:30"
        detected = datetime.fromisoformat("2025-01-01T06:00:00Z").timestamp()
        with self.app.state.sessions.begin() as db:
            db.get(Incident, "INC-1042").occurred_at = occurred
        with patch.object(hospital_service, "time", return_value=detected + 15.9) as clock:
            first = self.client.post(CARD, json=EVENT).json()
            self.assertEqual(first["timeline"], "T+15s")
            self.assertEqual(first["elapsed_seconds"], 15)
            clock.return_value = detected + 3601
            self.assertEqual(first, self.client.post(CARD, json=EVENT).json())
            other = self.client.post(CARD.replace("H1", "H3"), json=EVENT).json()
            self.assertEqual(other["timeline"], "T+3601s")

    def test_clock_skew_clamps_to_zero(self):
        with patch.object(hospital_service, "time", return_value=0):
            card = self.client.post(CARD, json=EVENT).json()
        self.assertEqual(card["timeline"], "T+00s")
        self.assertEqual(card["elapsed_seconds"], 0)

    def test_retries_deduplicate_and_respect_revoked_consent(self):
        with ThreadPoolExecutor(4) as pool:
            cards = list(pool.map(lambda _: self.client.post(CARD, json=EVENT).json(), range(4)))
        self.assertTrue(all(card == cards[0] for card in cards))
        self.assertEqual(cards[0]["blood_group"], "O+")
        with self.app.state.sessions.begin() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Prealert)), 1)
            sent = select(func.count()).select_from(Audit).where(Audit.action == "hospital.prealert")
            self.assertEqual(db.scalar(sent), 1)
            db.get(Incident, "INC-1042").share_blood_group = False
        self.assertIsNone(self.client.post(CARD, json=EVENT).json()["blood_group"])

    def test_rejected_requests_do_not_create_prealerts(self):
        for path, body, status in (
            (CARD, {"incident_id": "INC-WAIT"}, 409),
            (CARD, {"incident_id": "INC-CANCEL"}, 409),
            (CARD, {"incident_id": "UNKNOWN"}, 404),
            (CARD.replace("H1", "H2"), EVENT, 409),
            (CARD.replace("H1", "UNKNOWN"), EVENT, 404),
            (CARD, EVENT | {"severity_level": "LOW"}, 422),
            (CARD, EVENT | {"injury_hints": ["override"]}, 422),
        ):
            self.assertEqual(self.client.post(path, json=body).status_code, status)
        with self.app.state.sessions.begin() as db:
            db.get(Incident, "INC-1042").occurred_at = "missing"
        self.assertEqual(self.client.post(CARD, json=EVENT).status_code, 409)
        with self.app.state.sessions() as db:
            self.assertIsNone(db.scalar(select(Prealert)))
