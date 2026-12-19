import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.services import alert_service as sms
from app.services import ambulance_service as amb
from app.track_b.demo_db import Alert, Ambulance, Audit, Incident, Prealert, Volunteer
from app.track_b_demo import create_app
from app.utils.seed_demo import seed_demo

EVENT = {"incident_id": "INC-1042"}
ALERTS = "/api/incidents/INC-1042/alerts"
NEAR = "?lat=13.0067&lng=80.2206&radius_km=3"
ASSIGN = "/api/ambulances/assign"
TICK = "/api/ambulances/AMB-12/tick"


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.enterContext(
            TestClient(self.app, headers={"X-Demo-Key": "demo-coordinator"})
        )

    def test_no_alerts_before_confirmation_or_after_cancellation(self):
        for item in ("INC-CANCEL", "INC-WAIT"):
            for path, body in [
                (f"/api/incidents/{item}/alerts", {}),
                ("/api/hospitals/H1/prealert", {"incident_id": item}),
                (ASSIGN, {"incident_id": item}),
            ]:
                with self.subTest(path=path, item=item):
                    self.assertEqual(self.client.post(path, json=body).status_code, 409)
        with self.app.state.sessions() as db:
            self.assertIsNone(db.scalar(select(Alert)))
            self.assertIsNone(db.scalar(select(Prealert)))
            self.assertFalse(any(a.incident_id for a in db.scalars(select(Ambulance))))

    def test_mock_alerts_consent_duplicate_prevention_and_payload(self):
        self.assertEqual(self.client.get(ALERTS).json()["alerts"], [])
        self.assertEqual(self.client.post(ALERTS, json={"to": "unauthorised"}).status_code, 422)
        with self.app.state.sessions.begin() as db:
            event = db.get(Incident, "INC-1042")
            event.contacts = [*event.contacts, dict(event.contacts[0], id="C4")]
        with ThreadPoolExecutor(4) as pool:
            outcomes = list(pool.map(lambda _: self.client.post(ALERTS, json={}).json(), range(4)))
        history = self.client.get(ALERTS)
        self.assertTrue(all(e == history.json() for e in outcomes))
        alerts = outcomes[0]["alerts"]
        self.assertEqual([e["contact_id"] for e in alerts], ["C1", "C2"])
        self.assertNotIn("+1202", history.text)
        self.assertTrue(all(e["status"] == "mock_logged" for e in alerts))
        with self.app.state.sessions() as db:
            rows = list(db.scalars(select(Alert).order_by(Alert.contact_id)))
            self.assertEqual(len(rows), 2)
            payload = rows[0].payload
            self.assertEqual(
                payload, {"To": "+12025550101", "From": "CrashLink-Demo", "Body": alerts[0]["body"]}
            )
            self.assertIn("DEMO ONLY", payload["Body"])

    def test_trial_template_only_for_verified_recipient(self):
        requests = []

        def fake(request):
            requests.append(request)
            return httpx.Response(201, json={"sid": "simulated"})

        trial = sms.TwilioTrial(
            "test", "dummy", "trial", frozenset({"+12025550101"}), httpx.MockTransport(fake)
        )
        with self.app.state.sessions.begin() as db:
            result = sms.send(db, "INC-1042", trial)
            self.assertEqual([a.status for a in result.alerts], ["trial_simulated", "mock_logged"])
            self.assertEqual(result, sms.send(db, "INC-1042", trial))
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].url.host, "api.twilio.com")
        self.assertEqual(parse_qs(requests[0].content.decode())["Body"], ["sms_internal_alerts"])

    def test_provider_failure_falls_back_without_delivery_claims(self):
        def timeout(request):
            raise httpx.ReadTimeout("simulated")

        for handler in [
            timeout,
            lambda _: httpx.Response(403),
            lambda _: httpx.Response(200, json={}),
        ]:
            trial = sms.TwilioTrial(
                "test", "dummy", "trial", frozenset({"demo"}), httpx.MockTransport(handler)
            )
            self.assertEqual(trial.simulate("demo"), "mock_logged")

    def test_hospital_filter_and_minimum_data(self):
        path = "/api/hospitals/nearby" + NEAR
        self.assertEqual(
            [h["hospital_id"] for h in self.client.get(path).json()["hospitals"]], ["H1"]
        )
        all_near = self.client.get(path + "&trauma_only=false").json()["hospitals"]
        self.assertEqual([h["hospital_id"] for h in all_near], ["H2", "H1"])
        self.assertEqual(
            self.client.post("/api/hospitals/H2/prealert", json=EVENT).status_code, 409
        )
        card = self.client.post("/api/hospitals/H1/prealert", json=EVENT).json()
        self.assertEqual(card["blood_group"], "O+")
        self.assertEqual(card["status"], "simulated")
        self.assertNotIn("contacts", card)
        self.assertEqual(self.client.post("/api/hospitals/H1/prealert", json=EVENT).json(), card)
        other = self.client.post("/api/hospitals/H3/prealert", json={"incident_id": "INC-1039"})
        self.assertIsNone(other.json()["blood_group"])
        with self.app.state.sessions() as db:
            self.assertEqual(len(list(db.scalars(select(Prealert)))), 2)
            self.assertEqual(
                db.scalar(
                    select(func.count())
                    .select_from(Audit)
                    .where(Audit.action == "hospital.prealert")
                ),
                2,
            )

    def test_assignment_movement_and_arrival(self):
        path = "/api/ambulances/nearby" + NEAR
        self.assertEqual(self.client.get(path).json()["ambulances"][0]["ambulance_id"], "AMB-12")
        self.assertEqual(self.client.post(TICK, json={"seconds": 10}).status_code, 409)
        start = self.client.post(ASSIGN, json=EVENT).json()
        self.assertEqual(start["route_source"], "straight_line")
        self.assertEqual(self.client.get(path).json()["ambulances"], [])
        self.assertEqual(self.client.post(ASSIGN, json=EVENT).json(), start)
        for event, unit in [("INC-1039", "AMB-12"), ("INC-1042", "AMB-07")]:
            self.assertEqual(
                self.client.post(
                    ASSIGN, json={"incident_id": event, "ambulance_id": unit}
                ).status_code,
                409,
            )
        self.assertEqual(self.client.post(TICK, json={"seconds": 0}).status_code, 422)
        step = self.client.post(TICK, json={"seconds": 10}).json()
        self.assertEqual(step["eta_seconds"], start["eta_seconds"] - 10)
        self.assertNotEqual(step["position"], start["position"])
        end = self.client.post(TICK, json={"seconds": 3600}).json()
        self.assertEqual((end["status"], end["eta_seconds"]), ("arrived", 0))
        self.assertEqual(end["position"], {"lat": 13.0067, "lng": 80.2206})
        self.assertEqual(self.client.post(TICK, json={"seconds": 60}).json(), end)

    def test_missing_objects_and_no_free_vehicle(self):
        self.assertEqual(
            self.client.post(ASSIGN, json=EVENT | {"ambulance_id": "X"}).status_code, 404
        )
        self.assertEqual(self.client.get("/api/incidents/X/alerts").status_code, 404)
        self.assertEqual(self.client.get("/api/hospitals/nearby?lat=999&lng=0").status_code, 422)
        with self.app.state.sessions.begin() as db:
            for unit in db.scalars(select(Ambulance)):
                unit.lat = 0
        self.assertEqual(self.client.post(ASSIGN, json=EVENT).status_code, 409)

    def test_seed_is_repeatable_and_isolated(self):
        self.client.post(ALERTS, json={})
        with self.app.state.sessions.begin() as db:
            seed_demo(db)
            self.assertEqual(len(list(db.scalars(select(Volunteer)))), 5)
            self.assertEqual(len(list(db.scalars(select(Alert)))), 2)
        with TestClient(create_app(), headers={"X-Demo-Key": "demo-coordinator"}) as other:
            self.assertEqual(other.get(ALERTS).json()["alerts"], [])


class RoutingTests(unittest.TestCase):
    def test_geojson_coordinate_order_and_route_interpolation(self):
        import json

        def route(request):
            self.assertEqual(request.url.host, "api.heigit.org")
            self.assertEqual(request.headers["Authorization"], "test-only")
            self.assertEqual(json.loads(request.content)["coordinates"], [[80, 13], [80.02, 13]])
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "properties": {"summary": {"duration": 159.3}},
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [[80, 13], [80.01, 13.01], [80.02, 13]],
                            },
                        }
                    ]
                },
            )

        provider = amb.OpenRouteService("test-only", httpx.MockTransport(route))
        path, seconds, source = amb.estimate((13, 80), (13, 80.02), provider)
        self.assertEqual((seconds, source), (160, "openrouteservice"))
        self.assertEqual(path[1], (13.01, 80.01))
        self.assertAlmostEqual(amb.interpolate(path, 0.5)[0], 13.01)

    def test_unavailable_or_malformed_route_and_zero_distance(self):
        for response in [
            httpx.Response(503),
            httpx.Response(200, json={"features": []}),
            httpx.Response(200, text="broken JSON"),
        ]:
            provider = amb.OpenRouteService(
                "test-only", httpx.MockTransport(lambda _, r=response: r)
            )
            self.assertEqual(amb.estimate((13, 80), (13.1, 80.1), provider)[2], "straight_line")
        self.assertEqual(amb.estimate((13, 80), (13, 80))[1], 0)
