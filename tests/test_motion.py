"""Exercise rotational clearance on exported solids in installed coordinates."""

from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build123d as b
from OCP.TopAbs import TopAbs_COMPOUND

from cadwork.geometry import reopen
from cadwork.motion import RotationClearance, check_rotation


def ball(center, radius=1.0):
    return b.Solid.make_sphere(radius, b.Plane(center))


class MotionTests(unittest.TestCase):
    def setUp(self):
        # The moving centre is ten millimetres out along +X from the pivot.
        # It passes through the obstacle at +90 degrees around +Z.
        self.check = RotationClearance(
            "swing", "roller", "stop", (4, 5, 2), (0, 0, 2), "angle", 1, 0, 180
        )
        with tempfile.TemporaryDirectory() as folder:
            self.parts = {}
            for key, center in [("roller", (14, 5, 2)), ("stop", (4, 15, 2))]:
                path = Path(folder) / (key + ".step")
                self.assertTrue(b.export_step(ball(center), str(path)))
                self.parts[key] = reopen(path)

    def sweep(self, end, **changes):
        return check_rotation(
            replace(self.check, **changes), self.parts, {"angle": end}
        )

    def test_adaptive_check_finds_collision_between_clear_endpoints(self):
        result = self.sweep(180)
        self.assertFalse(result["passed"])
        self.assertEqual(result["status"], "interference")
        self.assertEqual(result["worst_deg"], 90)
        self.assertAlmostEqual(result["min_gap_mm"], 0)
        self.assertIsNone(result["lower_bound_mm"])
        for sample in result["samples"][::2]:
            self.assertAlmostEqual(sample["gap_mm"], math.sqrt(200) - 2, places=5)
        json.dumps(result, allow_nan=False)

    def test_full_turn_is_not_an_empty_sweep(self):
        result = self.sweep(360)
        self.assertEqual(result["status"], "interference")
        self.assertEqual(result["worst_deg"], 90)
        # Zero and 360 have the same placement, but bracket a whole revolution.
        self.assertEqual([s["angle_deg"] for s in result["samples"]], [0, 90, 180, 360])

    def test_signed_direction_and_bound(self):
        result = self.sweep(-180, start_deg=-20, max_step_deg=35)
        self.assertTrue(result["passed"])
        self.assertGreaterEqual(result["lower_bound_mm"], 1)
        self.assertLessEqual(result["lower_bound_mm"], result["min_gap_mm"])
        self.assertAlmostEqual(result["min_gap_mm"], math.sqrt(200) - 2, places=5)
        poses = [sample["angle_deg"] for sample in result["samples"]]
        self.assertEqual((poses[0], poses[-1]), (-20, -180))
        self.assertTrue(all(0 < a - b <= 35 for a, b in zip(poses, poses[1:])))
        self.assertFalse(self.sweep(-180, axis=(0, 0, -1))["passed"])
        # A missing relative placement or a cumulative transform would violate
        # the analytic gap for this absolute pose.
        self.assertAlmostEqual(self.sweep(30, start_deg=30)["min_gap_mm"], 8, places=5)

    def test_positive_but_insufficient_gap(self):
        result = self.sweep(75)
        self.assertFalse(result["passed"])
        self.assertEqual(result["status"], "insufficient_clearance")
        self.assertAlmostEqual(
            result["min_gap_mm"], 20 * math.sin(math.radians(7.5)) - 2, places=5
        )

    def test_containment_in_compound_wrappers(self):
        wrapped = {
            key: b.Compound(
                children=[b.Solid.make_box(size, size, size, b.Plane((-size / 2,) * 3))]
            ).wrapped
            for key, size in [("roller", 2), ("stop", 10)]
        }
        self.assertEqual(wrapped["stop"].ShapeType(), TopAbs_COMPOUND)
        result = check_rotation(self.check, wrapped, {"angle": 0})
        self.assertFalse(result["passed"])
        self.assertEqual(result["min_gap_mm"], 0)

    def test_budget_and_numerical_guard_fail_closed(self):
        with patch("cadwork.motion._MAX_SAMPLES", 2):
            # Both endpoints are clear. Their separation cannot certify the arc.
            result = self.sweep(180)
            self.assertEqual(result["sample_count"], 2)
            self.assertFalse(result["passed"])
            self.assertEqual(result["status"], "unresolved")
            self.assertIsNone(result["lower_bound_mm"])
        limit = self.sweep(0)["min_gap_mm"]
        self.assertEqual(self.sweep(0, min_gap_mm=limit)["status"], "unresolved")
        self.assertEqual(self.sweep(70, max_step_deg=0.001)["status"], "unresolved")

    def test_invalid_rotation(self):
        for change in [
            dict(fixed="roller"),
            dict(center=(0, 0)),
            dict(axis=(0, 0, 0)),
            dict(axis=(0, math.nan, 0)),
            dict(min_gap_mm=0),
            dict(start_deg=math.inf),
            dict(max_step_deg=-1),
            dict(max_step_deg=181),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(self.check, **change).validate()
        for end in (math.inf, math.nan, True):
            with self.assertRaises(ValueError):
                self.sweep(end)


if __name__ == "__main__":
    unittest.main()
