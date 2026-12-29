"""Independent drawing checks for the public slot and asymmetric blend."""

import contextlib
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from cadwork import ArcSlot, ConicBlend
from cadwork.runner import run

ROOT = Path(__file__).resolve().parents[1]


class ConstructionTests(unittest.TestCase):
    def test_reverse_travel_and_round_ends(self):
        for lo, hi in [(-35, 20), (20, -35), (-90, 90)]:
            slot = ArcSlot(20, 3, lo, hi).tool(z_min=-2, z_max=5)
            self.assertTrue(slot.is_valid)
            arc = math.radians(abs(hi - lo)) * 20
            self.assertAlmostEqual(slot.volume, 7 * (arc * 6 + 9 * math.pi), places=5)
            self.assertTrue(slot.is_inside((20, 0, 1)))
            self.assertFalse(slot.is_inside((0, 0, 1)))
            for angle in (lo, hi):
                a = math.radians(angle)
                self.assertTrue(slot.is_inside((20 * math.cos(a), 20 * math.sin(a), 1)))

    def test_blend_lands_do_not_rotate(self):
        for rho in (0.15, 0.5, 0.82):
            curve = ConicBlend((0, 0, 12), (16, 0, 12), (16, 0, 0), rho).edge()
            self.assertAlmostEqual(curve.tangent_at(0).X, 1)
            self.assertAlmostEqual(curve.tangent_at(1).Z, -1)

    def test_fairing_reopens_at_commanded_rise(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            out = Path(tmp) / "fairing"
            self.assertTrue(run(ROOT / "examples/fairing/study.py", out))
            rows = json.loads((out / "report.json").read_bytes())["results"]
            self.assertEqual(len(rows), 3)
            for row, expected in zip(rows, (5, 3.5, 6.5)):
                self.assertAlmostEqual(
                    row["measurements"]["profile"]["actual_mm"], expected
                )
                self.assertEqual(row["fit"], "unassessed")
                self.assertEqual(row["surfaces"], "unassessed")

    def test_bad_inputs_fail_before_modelling(self):
        for args in [
            (2, 2, 0, 45),
            (2, -1, 0, 30),
            (3, 1, 0, 181),
            (2, 1, 4, 4),
            (2, 1, 0, math.nan),
        ]:
            with self.assertRaises(ValueError):
                ArcSlot(*args)
        with self.assertRaises(ValueError):
            ArcSlot(4, 1, 0, 20).tool(1, 1)
        for rho in (0, 1, 2, math.nan):
            with self.assertRaises(ValueError):
                ConicBlend((0, 0, 0), (1, 0, 0), (1, 1, 0), rho)
        with self.assertRaises(ValueError):
            ConicBlend((0, 0, 0), (1, 0, 0), (3, 0, 0), 0.5)
