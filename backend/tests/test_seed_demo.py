"""Regression tests for the DEMO ONLY seed fixture."""

import os
import unittest
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.track_b.demo_db import Ambulance, Hospital, Incident, Supply, Volunteer, new_engine
from app.utils.seed_demo import seed_demo


MODELS = (Incident, Volunteer, Supply, Hospital, Ambulance)


class SeedDemoTests(unittest.TestCase):
    def setUp(self):
        self.engine = new_engine()
        self.session = Session(self.engine)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_seed_is_idempotent_and_every_record_is_labeled(self):
        self.assertEqual(seed_demo(self.session), 18)
        self.assertEqual(seed_demo(self.session), 0)
        self.assertEqual(
            [len(list(self.session.scalars(select(model)))) for model in MODELS],
            [4, 5, 4, 3, 2],
        )
        for model in MODELS:
            self.assertEqual({row.demo for row in self.session.scalars(select(model))}, {"DEMO ONLY"})

    def test_seed_contains_roles_consent_capabilities_and_supplies(self):
        seed_demo(self.session)
        volunteers = {
            row.id: row for row in self.session.scalars(select(Volunteer))
        }
        self.assertEqual(volunteers["R1"].role_tags, ["FIRST_AID", "CPR"])
        self.assertTrue(volunteers["R1"].consent)
        self.assertFalse(volunteers["R5"].consent)

        hospitals = {
            row.id: row for row in self.session.scalars(select(Hospital))
        }
        self.assertEqual(
            hospitals["H1"].capabilities,
            ["TRAUMA_LEVEL_1", "CT_SCAN", "BLOOD_BANK"],
        )
        self.assertEqual(hospitals["H2"].capabilities, ["CT_SCAN"])
        self.assertEqual(
            {row.kind for row in self.session.scalars(select(Supply))},
            {"AED", "first_aid_kit"},
        )

    def test_center_arguments_and_environment_are_supported(self):
        seed_demo(self.session, lat=51.5074, lng=-0.1278)
        incident = self.session.get(Incident, "INC-1042")
        self.assertEqual((incident.lat, incident.lng), (51.5074, -0.1278))

        other_engine = new_engine()
        try:
            with patch.dict(os.environ, {"DEMO_LAT": "35.6762", "DEMO_LNG": "139.6503"}):
                with Session(other_engine) as other, other.begin():
                    seed_demo(other)
                    tokyo = other.get(Incident, "INC-1042")
                    self.assertEqual((tokyo.lat, tokyo.lng), (35.6762, 139.6503))
        finally:
            other_engine.dispose()
