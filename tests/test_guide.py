"""A part can regenerate, fit and move, yet fail the owner's surface requirement."""

import contextlib
from dataclasses import replace
import io
import json
import math
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

from cadwork import Dimension, RotationFrame
from cadwork.compare import compare
from cadwork.replay import replay_nominal
from cadwork.runner import run, trial

GUIDE = Path(__file__).resolve().parents[1] / "examples/guide"


def initial():
    sys.path.insert(0, str(GUIDE))
    try:
        return runpy.run_path(str(GUIDE / "study.py"))["study"]
    finally:
        sys.path.pop(0)


def blank_volume():
    """Integrate the inward offsets of both round rims, then subtract the bores."""
    length = 32 * math.radians(102)
    width = 12
    perimeter = 2 * length + 2 * math.pi * width
    rims = sum(
        perimeter * r**2 * (1 - math.pi / 4) - math.pi * r**3 * (5 / 3 - math.pi / 2)
        for r in (5, 1.25)
    )
    holes = 2 * math.pi * (8 * 2.25**2 + 4 * 4.25**2)
    return 12 * (2 * length * width + math.pi * width**2) - rims - holes


class GuideTests(unittest.TestCase):
    def test_matching_orders_and_handoff(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            bad, good, next_order = [
                Path(tmp) / k for k in ("square", "guide", "second")
            ]
            self.assertFalse(run(GUIDE / "squared.py", bad))
            self.assertTrue(run(GUIDE / "study.py", good))
            self.assertTrue(run(GUIDE / "revision.py", next_order))
            report = compare(bad, good)
            self.assertEqual(report["cases"], 9)
            for stage in ("regeneration", "dimensions", "fit", "motion"):
                self.assertEqual(report["stages"][stage]["parent_pass"], 9)
                self.assertEqual(report["stages"][stage]["candidate_pass"], 9)
            self.assertEqual(len(report["stages"]["surfaces"]["repaired"]), 9)
            self.assertEqual(len(compare(good, bad)["stages"]["surfaces"]["lost"]), 9)
            with self.assertRaisesRegex(ValueError, "Unmatched study dimensions"):
                compare(good, next_order)
            replay = replay_nominal(good, next_order)
            self.assertTrue(replay["protected_samples_unchanged"])
            self.assertIn("swing", replay["parent"]["failed"])
            self.assertIn("end_cap", replay["parent"]["failed"])
            self.assertEqual(replay["parent"]["stages"]["surfaces"], "pass")
            self.assertTrue(replay["candidate_passed"])
            self.assertEqual(replay["candidate"]["failed"], [])
            for folder, angle, gap in [(good, 32, 1.5), (next_order, 51.5, 1.7)]:
                # A pocket can hide between individual surface probes.
                rows = json.loads((folder / "report.json").read_bytes())["results"]
                self.assertEqual(len(rows), 9)
                for case in rows:
                    g = case["values"]["clearance"]
                    length = 32 * math.radians(case["values"]["travel"])
                    w = 4 + g
                    tool = (5 + g) * (2 * w * length + math.pi * w**2)
                    self.assertAlmostEqual(
                        case["parts"]["cover"]["step_mm3"] + tool,
                        blank_volume(),
                        delta=0.001,
                    )
                    self.assertAlmostEqual(
                        case["parts"]["roller"]["step_mm3"], 112 * math.pi, delta=0.001
                    )
                row = json.loads((folder / "nominal/result.json").read_bytes())
                self.assertEqual(row["units"], {"travel": "deg", "clearance": "mm"})
                self.assertEqual(row["values"]["travel"], angle)
                self.assertEqual(
                    row["surface_checks"]["shoulders"]["measured_count"], 48
                )
                self.assertAlmostEqual(
                    row["measurements"]["end_cap"]["actual_mm"], 4 + gap
                )
                check = row["rotation_checks"]["swing"]
                self.assertAlmostEqual(check["min_gap_mm"], gap, places=5)
                self.assertGreaterEqual(check["lower_bound_mm"], 1)
                self.assertEqual(row["release"], "hold")

    def test_short_and_oversized_grooves(self):
        study = initial()
        with tempfile.TemporaryDirectory() as tmp:
            for travel, verdict in [(20, "fail"), (58, "pass")]:
                wrong = replace(
                    study, build=lambda v: study.build(dict(v, travel=travel))
                )
                row = trial(wrong, "nominal", {}, Path(tmp) / str(travel))
                self.assertEqual(row["dimensions"], "fail")
                self.assertEqual(row["fit"], "pass")
                self.assertEqual(row["surfaces"], "pass")
                self.assertEqual(row["motion"], verdict)

    def test_unscheduled_cuts_and_short_roller(self):
        from build123d import Solid, Plane

        study = initial()
        with tempfile.TemporaryDirectory() as tmp:
            for key, origin, radius, height, probe in (
                ("roller", (32, 0, -3), 5, 3, "roller_bottom"),
                ("cover", (32, 0, 10), 4, 3, "cover_top"),
                ("cover", (24, 7, -1), 2.5, 6, "inner_wall"),
            ):

                def bad(values):
                    parts = study.build(values)
                    tool = Solid.make_cylinder(radius, height, Plane(origin))
                    parts[key] = parts[key].cut(tool)
                    return parts

                row = trial(replace(study, build=bad), "nominal", {}, Path(tmp) / probe)
                self.assertEqual(row["regeneration"], "pass")
                self.assertFalse(row["measurements"][probe]["passed"])

    def test_unmatched_samples_and_rotation_are_rejected(self):
        study = initial()
        patch = study.surfaces[0]
        sweep = study.rotations[0]
        studies = [
            replace(study, surfaces=(replace(patch, tolerance_mm=0.02),)),
            replace(study, rotations=(replace(sweep, min_gap_mm=0.9),)),
        ]
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            from cadwork.runner import execute

            def exercise(s, name):
                small = replace(s, cases={"edit": {"clearance": 0.25, "travel": -10}})
                folder = Path(tmp) / name
                self.assertTrue(execute(small, GUIDE / "study.py", folder))
                return folder

            ref = exercise(study, "ref")
            for s, key in zip(studies, ("surfaces", "rotations")):
                candidate = exercise(s, key)
                with self.assertRaisesRegex(ValueError, "Unmatched study " + key):
                    compare(ref, candidate)

    def test_mixed_units_and_fixed_datum(self):
        study = initial()
        changes = [
            dict(dimensions=dict(study.dimensions, travel=Dimension(32, 10))),
            dict(
                dimensions=dict(study.dimensions, clearance=Dimension(1.5, 0.25, "cm"))
            ),
            dict(rotations=(replace(study.rotations[0], travel="missing"),)),
            dict(probes=tuple(p for p in study.probes if p.motion or p.frame)),
            dict(
                probes=tuple(
                    replace(p, frame=RotationFrame("clearance")) if p.frame else p
                    for p in study.probes
                )
            ),
            dict(surfaces=(replace(study.surfaces[0], name=study.probes[0].name),)),
        ]
        for item in changes:
            with self.assertRaises(ValueError):
                replace(study, **item).validate()

    def test_probe_in_an_offset_frame(self):
        frame = RotationFrame("turn", (1, 2, 3), (0, 2, 0))
        self.assertAlmostEqual(frame.rotate((2, 2, 3), {"turn": 90})[2], 2)
        self.assertAlmostEqual(frame.rotate((2, 2, 3), {"turn": -90})[2], 4)
