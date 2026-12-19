import unittest
from concurrent.futures import ThreadPoolExecutor
from time import time

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.track_b.common import distance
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
            json={"incident_id": incident, "action": action, "scene_safety_checked": action == "accept"},
        )

    def inbox(self, person="R1"):
        return self.client.get(
            f"/api/responders/{person}/inbox", headers={"X-Demo-Key": "demo-" + person}
        ).json()["invitation"]

    def test_two_volunteers_and_location_privacy(self):
        self.assertEqual(self.dispatch(limit=2).json()["notified"], ["R1", "R2"])
        first = self.inbox()
        point = first["location"]
        km = distance(13.0067, 80.2206, point["lat"], point["lng"])
        self.assertTrue(0.165 <= km <= 0.235, km)
        self.assertEqual(point, self.inbox()["location"])
        self.assertEqual(point, self.inbox("R2")["location"])
        self.assertEqual(first["supplies"], [])
        self.assertEqual(first["precision"], "approximate")
        self.assertTrue(first["checklist"])
        self.assertIn("Good Samaritan", first["good_samaritan_note"])
        self.assertFalse(first["scene_safety_checked"])
        self.assertEqual(self.reply(action="arrived").status_code, 409)
        accepted = self.reply().json()
        self.assertTrue(accepted["scene_safety_checked"])
        self.assertEqual(self.inbox(), accepted)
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

    def test_accept_requires_literal_true_even_on_replay(self):
        self.dispatch(limit=1)
        url = "/api/responders/R1/respond"
        key = {"X-Demo-Key": "demo-R1"}
        body = {"incident_id": "INC-1042", "action": "ACCEPT"}
        for fields in [{}, *[{"scene_safety_checked": v} for v in (False, "true", 1, None)]]:
            denied = self.client.post(url, headers=key, json=body | fields)
            self.assertEqual(denied.status_code, 422)
            self.assertNotIn("13.0067", denied.text)
            self.assertEqual(self.inbox()["status"], "offered")
        accepted = self.client.post(url, headers=key, json=body | {"scene_safety_checked": True})
        self.assertEqual(accepted.json()["precision"], "exact")
        self.assertEqual(self.client.post(url, headers=key, json=body).status_code, 422)
        with self.app.state.sessions() as db:
            self.assertTrue(db.get(Invitation, ("INC-1042", "R1")).scene_safety_checked)

    def test_db_rejects_unsafe_acceptance(self):
        self.dispatch(limit=1)
        with self.assertRaises(IntegrityError), self.app.state.sessions.begin() as db:
            db.get(Invitation, ("INC-1042", "R1")).status = "accepted"
        self.assertEqual(self.inbox()["precision"], "approximate")

    def test_coordinates_and_escalation(self):
        path = "/api/responders/nearby?lat=13.0067&lng=80.2206"
        local = self.client.get(path, headers=OPS).json()
        self.assertEqual(local["radius_km"], 1)
        self.assertEqual([p["responder_id"] for p in local["responders"]], ["R1", "R2", "R3"])
        for person in local["responders"]:
            self.assertFalse({"lat", "lng", "location", "responder_key"} & person.keys())
        extra = self.client.get(path + "&radius_km=1&need_more_help=true", headers=OPS).json()
        self.assertEqual(extra["radius_km"], 3)
        self.assertEqual(extra["responders"][-1]["responder_id"], "R4")
        self.assertIsNone(self.inbox())
        self.assertEqual(self.dispatch(skill="cpr").json()["notified"], ["R1"])
        sent = self.dispatch(skill="cpr", NEED_MORE_HELP=True).json()
        self.assertEqual(sent["notified"], ["R4"])
        self.assertEqual(sent["total_notified"], 2)
        self.assertEqual(sent["radius_km"], 3)
        self.assertEqual(self.dispatch(need_more_help=True).json()["total_notified"], 3)
        self.assertEqual(self.dispatch(need_more_help=True).json()["notified"], [])

    def test_reject_invalid_or_ambiguous_coordinates(self):
        for query in ("", "lat=13", "lng=80", "lat=nan&lng=80", "lat=13&lng=181",
                      "incident_id=INC-1042&lat=13&lng=80", "lat=13&lng=80&radius_km=0"):
            result = self.client.get("/api/responders/nearby?" + query, headers=OPS)
            self.assertEqual(result.status_code, 422, query)

    def test_role_matching_and_split(self):
        preferred = self.client.get(SEARCH + "&preferred_role=BLEEDING_CONTROL", headers=OPS)
        self.assertEqual(preferred.json()["responders"][0]["responder_id"], "R2")
        sent = self.dispatch().json()
        self.assertEqual(sent["assignments"], {
            "R1": "CPR", "R2": "BLEEDING_CONTROL", "R3": "FIRST_AID"
        })
        for person, role in sent["assignments"].items():
            self.assertEqual(self.inbox(person)["role_tag"], role)
        declined = self.reply(action="decline").json()
        self.assertIsNone(declined["location"])
        self.assertEqual(declined["supplies"], [])

    def test_registered_traffic_volunteer_and_withdrawal(self):
        body = dict(lat=13.007, lng=80.221, skills=["TRAFFIC_CONTROL"],
                    role_tags=["TRAFFIC_CONTROL"], available=True, consent=True)
        for bad in ({"consent": 1}, {"role_tags": []}, {"role_tags": ["OTHER"]},
                    {"role_tags": ["CPR", "CPR"]}):
            self.assertEqual(self.client.post("/api/responders", json=body | bad).status_code, 422)
        registered = self.client.post("/api/responders", json=body).json()
        rid = registered["responder_id"]
        key = {"X-Demo-Key": registered["responder_key"]}
        sent = self.dispatch(skill="traffic_control").json()
        self.assertEqual(sent["assignments"], {rid: "TRAFFIC_CONTROL"})
        path = "/api/responders/" + rid
        accept = {"incident_id": "INC-1042", "action": "accept", "scene_safety_checked": True}
        self.assertEqual(self.client.post(path + "/respond", headers=key, json=accept).status_code, 200)
        self.client.patch(path, headers=key, json={"available": True, "consent": False})
        self.assertIsNone(self.client.get(path + "/inbox", headers=key).json()["invitation"])
        self.assertEqual(self.client.post(path + "/respond", headers=key, json=accept).status_code, 409)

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
