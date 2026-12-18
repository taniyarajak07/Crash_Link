import unittest

from pydantic import ValidationError

from app.services.severity_engine import Signals, assess


def score(**changes):
    values = dict(
        impact_g=0, speed_drop_kmh=0, local_hour=12, rollover=False, vulnerable_road_user=False
    )
    return assess(Signals(**(values | changes)))


class SeverityTests(unittest.TestCase):
    def test_levels_and_dashboard_examples(self):
        for g, drop, band, points in [
            (1.9, 0, "LOW", 0),
            (2, 10, "MODERATE", 26),
            (4.1, 38, "HIGH", 76),
            (5.2, 60, "CRITICAL", 92),
        ]:
            with self.subTest(g=g):
                result = score(impact_g=g, speed_drop_kmh=drop)
                self.assertEqual((result.severity_level, result.severity_score), (band, points))
                self.assertTrue(result.reasons)

    def test_boundary_inclusive(self):
        self.assertEqual(score(rollover=True).severity_level, "MODERATE")
        self.assertEqual(score(impact_g=5).severity_level, "HIGH")
        self.assertEqual(score(impact_g=5, rollover=True).severity_level, "CRITICAL")

    def test_context_and_determinism(self):
        self.assertEqual(score(local_hour=21).severity_score, 0)
        self.assertEqual(score(local_hour=22).severity_score, 5)
        self.assertEqual(score(local_hour=5).severity_score, 5)
        self.assertEqual(score(local_hour=6).severity_score, 0)
        self.assertEqual(score(vulnerable_road_user=True).severity_score, 10)
        factors = dict(
            impact_g=5, speed_drop_kmh=70, rollover=True, vulnerable_road_user=True, local_hour=1
        )
        self.assertEqual(score(**factors), score(**factors))
        self.assertEqual(score(**factors).severity_score, 100)
        self.assertEqual(len(score(**factors).reasons), 5)

    def test_rejects_invalid_input(self):
        for changes in [
            dict(impact_g=-1),
            dict(speed_drop_kmh=float("nan")),
            dict(impact_g=float("inf")),
            dict(local_hour=24),
            dict(local_hour=-1),
            dict(rollover="yes"),
            dict(impact_g=True),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                score(**changes)
