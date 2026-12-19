import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class DemoFlowTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("app.demo_api._incidents", {}))
        self.client = self.enterContext(TestClient(app))
        self.payload = {
            "client_id": "phone-1",
            "detected_at": (datetime.now(timezone.utc) - timedelta(seconds=12)).isoformat(),
            "lat": 13.0067,
            "lng": 80.2206,
            "sensor_summary": {"peak_g": 6, "speed_before": 65, "speed_after": 0},
        }

    def test_post_retry_status_and_prealert(self):
        with self.client.websocket_connect("/ws/incidents") as ws:
            response = self.client.post("/api/incidents", json=self.payload)
            self.assertEqual(response.status_code, 201)
            row = response.json()
            message = ws.receive_json()
            self.assertEqual(message["event"], "incident_created")
            self.assertEqual(message["data"], row)
            self.assertEqual(message["label"], "DEMO ONLY")
            self.assertGreaterEqual(message["elapsed_seconds"], 12)
            path = "/api/incidents/" + row["id"]
            retry = self.client.post("/api/incidents", json=self.payload)
            self.assertEqual(retry.json()["id"], row["id"])
            self.assertEqual(self.client.get("/api/incidents").json(), [row])
            changes = {"status": "resolved", "severity_level": "LOW"}
            self.client.patch(path, json=changes).raise_for_status()
            # A duplicate POST must not have queued a second creation event.
            update = ws.receive_json()
            self.assertEqual(update["event"], "incident_status_updated")
            self.assertEqual(update["data"]["severity_level"], "LOW")
            self.client.post(path + "/hospital-prealert").raise_for_status()
            self.assertEqual(ws.receive_json()["event"], "hospital_prealerted")
            saved = self.client.get("/api/incidents").json()[0]
            self.assertEqual(saved["status"], "resolved")
            self.assertEqual(saved["hospital_id"], "H-1")

    def test_nearby_resources_and_validation(self):
        for kind in ("responders", "hospitals", "ambulances"):
            path = f"/api/{kind}/nearby"
            rows = self.client.get(path, params={"lat": 13.0067, "lng": 80.2206}).json()
            self.assertTrue(rows)
            self.assertTrue(all(r["label"] == "DEMO ONLY" for r in rows))
            self.assertEqual(self.client.get(path + "?lat=0&lng=0").json(), [])
        invalid = dict(self.payload, lat=91)
        self.assertEqual(self.client.post("/api/incidents", json=invalid).status_code, 422)
        self.assertEqual(self.client.get("/api/incidents").json(), [])
