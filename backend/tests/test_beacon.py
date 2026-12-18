import unittest
from concurrent.futures import ThreadPoolExecutor
from time import time

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.track_b.demo_db import Audit, Incident, Invitation
from app.track_b_demo import create_app

OPS = {"X-Demo-Key": "demo-coordinator"}
BEACON = "/api/incidents/INC-1042/beacon"
SEARCH = "/api/responders/nearby?incident_id=INC-1042"


class BeaconTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.enterContext(TestClient(self.app))

    def dispatch(self, path=BEACON, **body):
        return self.client.post(path, headers=OPS, json=body)

    def reply(self, person="R1", action="accept", incident="INC-1042"):
        return self.client.post(
            f"/api/responders/{person}/respond",
            headers={"X-Demo-Key": "demo-" + person},
            json={"incident_id": incident, "action": action},
        )

    def inbox(self, person="R1"):
        return self.client.get(
            f"/api/responders/{person}/inbox", headers={"X-Demo-Key": "demo-" + person}
        ).json()["invitation"]

    def test_two_volunteers_and_location_privacy(self):
        self.assertEqual(self.dispatch(limit=2).json()["notified"], ["R1", "R2"])
        first = self.inbox()
        self.assertEqual(first["location"], {"lat": 13.01, "lng": 80.22})
        self.assertEqual(first["supplies"], [])
        self.assertEqual(first["precision"], "approximate")
        self.assertTrue(first["checklist"])
        self.assertEqual(self.reply(action="arrived").status_code, 409)
        accepted = self.reply().json()
        self.assertEqual(accepted["location"], {"lat": 13.0067, "lng": 80.2206})
        self.assertEqual({p["kind"] for p in accepted["supplies"]}, {"AED", "first_aid_kit"})
        self.assertEqual(accepted, self.reply().json())
        self.assertEqual(self.inbox("R2")["precision"], "approximate")
        self.assertEqual(self.reply("R2").json()["status"], "accepted")
        self.assertEqual(self.reply(action="arrived").json()["status"], "arrived")
        self.assertEqual(self.reply(action="decline").status_code, 409)
        with self.app.state.sessions() as db:
            actions = list(db.scalars(select(Audit.action)))
            self.assertIn("beacon.view.approximate", actions)
            self.assertIn("beacon.view.exact", actions)

    def test_cannot_respond_for_someone_else_or_without_invitation(self):
        self.assertEqual(self.reply().status_code, 404)
        self.dispatch()
        self.assertEqual(
            self.client.get(
                "/api/responders/R2/inbox", headers={"X-Demo-Key": "demo-R1"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(SEARCH, headers={"X-Demo-Key": "demo-R1"}).status_code, 403
        )
        self.assertEqual(self.client.post(BEACON, json={}).status_code, 422)

    def test_registration_and_consent(self):
        body = dict(lat=13.0067, lng=80.2206, skills=["cpr"], available=True, consent=False)
        self.assertEqual(
            self.client.post("/api/responders", json=body | {"lat": 99}).status_code, 422
        )
        self.assertEqual(
            self.client.post("/api/responders", json=body | {"skills": []}).status_code, 422
        )
        self.assertEqual(
            self.client.post("/api/responders", json=body | {"skills": ["cpr"] * 2}).status_code,
            422,
        )
        result = self.client.post("/api/responders", json=body)
        self.assertEqual(result.status_code, 201)
        rid = result.json()["responder_id"]
        token = {"X-Demo-Key": result.json()["responder_key"]}
        path = "/api/responders/" + rid
        self.assertNotIn(rid, self.client.get(SEARCH, headers=OPS).text)
        self.client.patch(path, json={"available": True, "consent": True}, headers=token)
        self.assertEqual(self.dispatch(limit=1).json()["notified"], [rid])
        for active, allowed in [(False, True), (True, False)]:
            self.assertEqual(
                self.client.patch(
                    path, json={"available": active, "consent": allowed}, headers=token
                ).status_code,
                200,
            )
            self.assertIsNone(self.client.get(path + "/inbox", headers=token).json()["invitation"])
            self.assertNotIn(rid, self.client.get(SEARCH, headers=OPS).text)

    def test_skill_filter_distance_and_cap_under_concurrent_retries(self):
        result = self.client.get(SEARCH + "&radius_km=1&skill=cpr", headers=OPS)
        self.assertEqual([r["responder_id"] for r in result.json()["responders"]], ["R1"])
        self.assertEqual(self.client.get(SEARCH + "&radius_km=-1", headers=OPS).status_code, 422)
        self.assertEqual(self.dispatch(limit=4).status_code, 422)
        with ThreadPoolExecutor(5) as pool:
            batches = list(pool.map(lambda _: self.dispatch(limit=2).json()["notified"], range(5)))
        sent = sum(batches, [])
        self.assertEqual(len(sent), 3)
        self.assertEqual(set(sent), {"R1", "R2", "R3"})
        self.assertEqual(self.reply(action="decline").json()["precision"], "hidden")
        self.assertIsNone(self.inbox())
        self.assertEqual(self.reply().status_code, 409)
        self.assertEqual(self.dispatch().json()["notified"], [])

    def test_quiet_period_and_one_active_across_incidents(self):
        self.dispatch(limit=2)
        self.reply()
        self.reply("R2", "decline")
        other = "/api/responders/nearby?incident_id=INC-1039&radius_km=30"
        for person in ["R1", "R2"]:
            self.assertNotIn(person, self.client.get(other, headers=OPS).text)
        with self.app.state.sessions.begin() as db:
            for invite in db.scalars(select(Invitation)):
                invite.created -= 901
        result = self.client.get(other, headers=OPS).text
        self.assertNotIn("R1", result)
        self.assertIn("R2", result)

    def test_offer_expiry(self):
        self.dispatch(limit=1)
        with self.app.state.sessions.begin() as db:
            db.get(Invitation, ("INC-1042", "R1")).created -= 301
        self.assertIsNone(self.inbox())
        self.assertEqual(self.reply().status_code, 409)

    def test_countdown_and_cancel(self):
        for event in ("INC-WAIT", "INC-CANCEL"):
            self.assertEqual(self.dispatch(f"/api/incidents/{event}/beacon").status_code, 409)
        with self.app.state.sessions.begin() as db:
            db.get(Incident, "INC-1042").countdown_ends = int(time()) + 60
        self.assertEqual(self.dispatch().status_code, 409)
        self.assertIsNone(self.inbox())
