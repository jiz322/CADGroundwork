"""Calibrate sampled surface checks against independently altered STEP solids."""

from dataclasses import asdict, replace
import json
import math
from pathlib import Path
import tempfile
import unittest

import build123d as b

from cadwork.geometry import reopen
from cadwork.surfaces import ProtectedSurface, SurfaceSample, check_surface


class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.blank = b.Solid.make_box(5, 5, 5)
        self.top = ProtectedSurface(
            "top", "block", (SurfaceSample((2, 2, 5), (0, 0, 1)),)
        )

    def measure(self, surface, solid):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "block.step"
            self.assertTrue(b.export_step(solid, str(path)))
            result = check_surface(surface, {"block": reopen(path)})
        json.dumps(result, allow_nan=False)
        return result

    def test_fillet_survives_unrelated_pocket(self):
        (edge,) = [
            e
            for e in self.blank.edges()
            if (e.center() - b.Vector(5, 2.5, 5)).length < 1e-6
        ]
        rounded = self.blank.fillet(1, [edge])
        skin = ProtectedSurface.capture(
            "blend",
            "block",
            rounded,
            [((4.6, y, 4.0), (4.6, y, 5.2)) for y in (1, 2.5, 4)],
            tolerance_mm=0.005,
            tolerance_deg=0.02,
        )
        json.dumps(asdict(skin), allow_nan=False)
        first = skin.samples[0]
        self.assertLess(math.dist(first.point, (4.6, 1, 4.8)), 1e-7)
        self.assertLess(math.dist(first.normal, (0.6, 0, 0.8)), 1e-7)
        pocket = b.Solid.make_cylinder(0.8, 3, b.Plane((2, 2, -1)))
        result = self.measure(skin, rounded.cut(pocket))
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["measured_count"], 3)
        self.assertLess(result["max_error_mm"], 1e-6)
        self.assertLess(result["max_angle_deg"], 1e-5)
        self.assertFalse(self.measure(skin, self.blank.cut(pocket))["passed"])

    def test_signed_offset_and_pure_tilt(self):
        for offset in (-0.02, 0.02):
            shifted = self.blank.moved(b.Pos(Z=offset))
            result = self.measure(self.top, shifted)
            self.assertFalse(result["passed"])
            self.assertAlmostEqual(result["worst"]["signed_mm"], offset)
            self.assertAlmostEqual(result["max_error_mm"], abs(offset))
            self.assertAlmostEqual(result["max_angle_deg"], 0)
        tilted = self.blank.rotate(b.Axis((2, 2, 5), (1, 0, 0)), 0.25)
        result = self.measure(self.top, tilted)
        self.assertFalse(result["passed"])
        self.assertAlmostEqual(result["max_error_mm"], 0)
        self.assertAlmostEqual(result["max_angle_deg"], 0.25)

    def test_reversed_normal_is_a_failure(self):
        # The bottom of another block occupies the original top plane.
        result = self.measure(self.top, self.blank.moved(b.Pos(Z=5)))
        self.assertFalse(result["passed"])
        self.assertAlmostEqual(result["max_error_mm"], 0)
        self.assertAlmostEqual(result["max_angle_deg"], 180)

    def test_unresolved_measurements_fail_closed(self):
        thin = b.Solid.make_box(5, 5, 0.025, b.Plane((0, 0, 4.975)))
        missing = self.blank.moved(b.Pos(X=6))
        for shape in (missing, thin):
            result = self.measure(self.top, shape)
            self.assertFalse(result["passed"])
            self.assertEqual(result["measured_count"], 0)
            self.assertIsNone(result["max_error_mm"])
            self.assertIsNone(result["max_angle_deg"])
            self.assertIn("error", result["worst"])
        mixed = replace(
            self.top, samples=(*self.top.samples, SurfaceSample((8, 2, 5), (0, 0, 1)))
        )
        result = self.measure(mixed, self.blank)
        self.assertFalse(result["passed"])
        self.assertEqual(result["sample_count"], 2)
        self.assertEqual(result["measured_count"], 1)
        self.assertEqual(result["worst"]["index"], 1)

    def test_reject_invalid_references(self):
        for start, end in [
            ((2, 2, 1), (2, 2, 1)),  # zero length
            ((2, 2, 2), (2, 2, 4)),  # no hit
            ((2, 2, -1), (2, 2, 6)),  # two hits
            ((2, 2, 1), (2, 2, 5)),  # endpoint
            ((0, 2, 1), (0, 2, 6)),  # trim
        ]:
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                ProtectedSurface.capture("top", "block", self.blank, [(start, end)])
        for change in [
            dict(samples=()),
            dict(samples=(SurfaceSample((0, 0, 0), (0, 0, 2)),)),
            dict(samples=(SurfaceSample((0, 0, math.inf), (0, 0, 1)),)),
            dict(tolerance_deg=180),
            dict(tolerance_deg=0),
            dict(tolerance_mm=math.nan),
            dict(tolerance_mm=False),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(self.top, **change).validate()
