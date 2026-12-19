"""Exercise the ambulance API against SQLite and simulated ORS responses only."""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.services import ambulance_service as amb
from app.track_b.common import distance
from app.track_b.demo_db import Ambulance, Audit, Incident
from app.track_b_demo import create_app

API = "/api/ambulances"
ASSIGN = API + "/assign"
TICK = API + "/AMB-12/tick"
EVENT = {"incident_id": "INC-1042"}
NEAR = API + "/nearby?lat=13.0067&lng=80.2206&radius_km=20"
KEY = {"X-Demo-Key": "demo-coordinator"}
START = (13.015, 80.230)
END = (13.0067, 80.2206)


def directions(duration=1200.1):
    return httpx.Response(200, json={"features": [{
        "properties": {"summary": {"duration": duration}},
        "geometry": {
            "type": "LineString",
            "coordinates": [[80.2301, 13.015], [80.227, 13.011], [80.2207, 13.0067]],
        },
    }]})


class AmbulanceTests(unittest.TestCase):
    def setUp(self):
        self.http = self.enterContext(patch.object(httpx.HTTPTransport, "handle_request"))
        self.http.return_value = directions()
        self.app = create_app(ors_api_key="  test-only  ")
        self.client = self.enterContext(TestClient(self.app, headers=KEY))

    def assign(self):
        response = self.client.post(ASSIGN, json=EVENT)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("test-only", response.text)
        return response.json()

    def tick(self, seconds):
        response = self.client.post(TICK, json={"seconds": seconds})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_nearby_sorted_and_busy_unit_excluded(self):
        fleet = self.client.get(NEAR).json()
        self.assertEqual(fleet["demo"], "DEMO ONLY")
        self.assertEqual([v["ambulance_id"] for v in fleet["ambulances"]], ["AMB-12", "AMB-07"])
        self.http.assert_not_called()
        self.assertEqual(self.assign()["ambulance_id"], "AMB-12")
        remaining = self.client.get(NEAR).json()["ambulances"]
        self.assertEqual([v["ambulance_id"] for v in remaining], ["AMB-07"])

    def test_closest_busy_uses_next_available(self):
        with self.app.state.sessions.begin() as db:
            db.get(Ambulance, "AMB-12").incident_id = "INC-1039"
        self.assertEqual(self.assign()["ambulance_id"], "AMB-07")

    def test_ors_call_and_retries_use_one_saved_route(self):
        with ThreadPoolExecutor(4) as pool:
            trips = list(pool.map(lambda _: self.assign(), range(4)))
        first = trips[0]
        self.assertTrue(all(t == first for t in trips))
        self.assertEqual(first["route_source"], "openrouteservice")
        self.assertEqual(first["eta_seconds"], 1201)
        self.assertEqual(first["route"], [list(START), [13.011, 80.227], list(END)])
        self.assertFalse(first["handover_pin_expired"])
        request = self.http.call_args.args[0]
        self.assertEqual(str(request.url), amb.ORS_URL)
        self.assertEqual(request.headers["Authorization"], "test-only")
        self.assertEqual(json.loads(request.content), {
            "coordinates": [list(START[::-1]), list(END[::-1])], "instructions": False,
        })
        step = self.tick(30)
        self.assertEqual(step["eta_seconds"], 1171)
        self.assertEqual(self.assign(), step)
        self.http.assert_called_once()
        with self.app.state.sessions() as db:
            actions = list(db.scalars(select(Audit.action)))
            self.assertEqual(actions.count("ambulance.assign"), 1)

    def test_blank_key_fallback_progress_and_arrival(self):
        with TestClient(create_app(ors_api_key="  "), headers=KEY) as client:
            trip = client.post(ASSIGN, json=EVENT).json()
            km = distance(*START, *END)
            self.assertEqual(trip["eta_seconds"], ceil(km * 3600 / 30))
            self.assertEqual(trip["route_source"], "straight_line")
            self.assertFalse(trip["handover_pin_expired"])
            step = client.post(TICK, json={"seconds": 60}).json()
            pos = step["position"]
            self.assertLess(distance(pos["lat"], pos["lng"], *END), km)
            self.assertEqual(step["eta_seconds"], trip["eta_seconds"] - 60)
            end = client.post(TICK, json={"seconds": 3600}).json()
            self.assertEqual(end["position"], {"lat": END[0], "lng": END[1]})
            self.assertEqual(end["status"], "arrived")
            self.assertEqual(end["eta_seconds"], 0)
            self.assertTrue(end["handover_pin_expired"])
            self.assertEqual(client.post(TICK, json={"seconds": 1}).json(), end)
            self.assertEqual(client.post(ASSIGN, json=EVENT).json(), end)
        self.http.assert_not_called()

    def test_errors_and_invalid_routes_fall_back(self):
        for failure in (
            httpx.ReadTimeout("timeout"), httpx.Response(401), httpx.Response(429),
            httpx.Response(503), httpx.Response(200, text="bad JSON"),
            httpx.Response(200, json={"features": []}), directions(-3), directions(True),
        ):
            self.http.side_effect = [failure]
            with TestClient(create_app(ors_api_key="test"), headers=KEY) as client:
                trip = client.post(ASSIGN, json=EVENT).json()
                self.assertEqual(trip["route_source"], "straight_line")
                self.assertEqual(trip["route"], [list(START), list(END)])
                self.assertEqual(trip["demo"], "DEMO ONLY")

    def test_simulated_expiry_before_arrival(self):
        self.assign()
        self.assertFalse(self.tick(899)["handover_pin_expired"])
        expired = self.tick(1)
        self.assertTrue(expired["handover_pin_expired"])
        self.assertEqual(expired["status"], "en_route")
        self.assertTrue(self.assign()["handover_pin_expired"])

    def test_wall_clock_expiry_does_not_extend_on_retry(self):
        with patch.object(amb, "time", return_value=1000) as clock:
            self.assign()
            clock.return_value = 1899.9
            self.assertFalse(self.assign()["handover_pin_expired"])
            clock.return_value = 1900
            expired = self.assign()
            self.assertTrue(expired["handover_pin_expired"])
            self.assertEqual(expired["eta_seconds"], 1201)
            self.assertTrue(self.tick(1)["handover_pin_expired"])
        self.http.assert_called_once()

    def test_already_at_incident(self):
        with self.app.state.sessions.begin() as db:
            unit = db.get(Ambulance, "AMB-12")
            unit.lat, unit.lng = END
        trip = self.assign()
        self.assertEqual(trip["status"], "arrived")
        self.assertEqual(trip["eta_seconds"], 0)
        self.assertTrue(trip["handover_pin_expired"])
        self.assertEqual(self.tick(10), trip)
        self.http.assert_not_called()

    def test_exact_arrival_and_dateline(self):
        lat, lng = amb.interpolate([(0, 179.9), (0, -179.9)], 0.5)
        self.assertEqual(lat, 0)
        self.assertAlmostEqual(abs(lng), 180)
        with self.app.state.sessions.begin() as db:
            db.get(Incident, "INC-1042").lat = 13.0067123456
        self.assign()
        self.assertEqual(self.tick(3600)["position"]["lat"], 13.0067123456)

    def test_rejected_inputs_do_not_contact_ors(self):
        self.assertEqual(self.client.get(NEAR, headers={"X-Demo-Key": "wrong"}).status_code, 403)
        self.assertEqual(self.client.post(TICK, json={"seconds": 1}).status_code, 409)
        for value in (0, -1, 3601, 1.5, True):
            self.assertEqual(self.client.post(TICK, json={"seconds": value}).status_code, 422)
        for incident in ("INC-WAIT", "INC-CANCEL"):
            result = self.client.post(ASSIGN, json={"incident_id": incident})
            self.assertEqual(result.status_code, 409)
        self.assertEqual(self.client.post(ASSIGN, json=EVENT | {"ors_api_key": "x"}).status_code, 422)
        self.http.assert_not_called()
