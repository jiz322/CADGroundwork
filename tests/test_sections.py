"""Geometric negative controls for standalone inspection and archived contracts."""

import contextlib
import csv
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest

import build123d as b

from cadwork import RotationFrame, Section, SectionRay, SectionTrace
from cadwork.compare import compare, load
from cadwork.geometry import digest
from cadwork.inspection import inspect
from cadwork.replay import replay_nominal
from cadwork.runner import run
from cadwork.sections import check_section, check_trace

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sections"


def box(x, y, z, at=(0, 0, 0)):
    return b.Solid.make_box(x, y, z).translate(at)


class Sections(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = box(10, 5, 3)
        self.solids = {"part": self.model.wrapped}
        self.ray = SectionRay("part", (1, 2, 6), (1, 2, -1), "wall")
        self.trace = SectionTrace(
            "rail", "part", (0, 2, 6), (10, 2, 6), (0, 0, -5), 10, 2, 10, 0.1
        )

    def test_wall_is_contiguous_and_outside_to_outside(self):
        wall = Section("roof", self.ray, min_mm=2.9)
        read = check_section(wall, self.solids)
        self.assertTrue(read["passed"])
        self.assertAlmostEqual(read["actual_mm"], 3)
        self.assertFalse(
            check_section(replace(wall, min_mm=3.2), self.solids)["passed"]
        )
        split = self.model.cut(box(5, 7, 1, (-1, -1, 1)))
        result = check_section(wall, {"part": split.wrapped})
        self.assertFalse(result["resolved"])
        self.assertIn("one wall", result["samples"][0]["error"])
        for ray in (
            replace(self.ray, end=(1, 2, 1)),
            replace(self.ray, part="absent"),
            replace(self.ray, start=(0, 2, 6), end=(0, 2, -1)),
        ):
            self.assertFalse(
                check_section(replace(wall, first=ray), self.solids)["passed"]
            )

    def test_clear_segment_fails_on_blocked_and_coplanar_paths(self):
        clear = Section("open", replace(self.ray, kind="clear"))
        result = check_section(clear, self.solids)
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["samples"][0]["hits_mm"]), 2)
        for x, expect in [(-1, True), (0, False), (1, False)]:
            ray = SectionRay("part", (x, 2, 6), (x, 2, -1), "clear")
            self.assertEqual(
                check_section(Section("c", ray), self.solids)["passed"], expect
            )

    def test_direction_sign_rotation_and_one_hit(self):
        a = SectionRay("part", (1, 2, 6), (1, 2, 1))
        test = Section("step", a, replace(a, start=(1, 2, 5)), min_mm=0.99, max_mm=1.01)
        self.assertAlmostEqual(check_section(test, self.solids)["actual_mm"], 1)
        self.assertFalse(
            check_section(replace(test, first=test.second, second=a), self.solids)[
                "passed"
            ]
        )
        moved = RotationFrame("angle")
        world = {"part": self.model.rotate(b.Axis.Z, 90).wrapped}
        self.assertTrue(
            check_section(replace(test, frame=moved), world, {"angle": 90})["passed"]
        )
        self.assertTrue(
            check_trace(replace(self.trace, frame=moved), world, {"angle": 90})[
                "passed"
            ]
        )
        self.assertFalse(check_trace(self.trace, world)["passed"])
        upside = {"part": box(10, 5, 5, (0, 0, 3)).wrapped}
        for part in (upside, {"part": box(10, 5, 1, (0, 0, 3)).wrapped}):
            self.assertFalse(check_section(test, part)["resolved"])
            self.assertFalse(check_trace(self.trace, part)["passed"])

    def test_interleave_detects_periodic_ribs_between_flats(self):
        ribs = [box(0.2, 5, 2, (i + 0.4, 0, 2)) for i in range(10)]
        part = self.model.fuse(*ribs)
        output = check_trace(self.trace, {"part": part.wrapped})
        self.assertFalse(output["passed"])
        self.assertTrue(all(g["passed"] for g in output["grids"][:3]))
        merged = output["grids"][-1]
        self.assertEqual(merged["phase"], "combined")
        self.assertAlmostEqual(merged["backtrack_mm"], 1)
        self.assertGreater(merged["turn_deg"], 90)
        self.assertTrue(check_trace(self.trace, self.solids)["passed"])

    def test_rotated_flat_and_zero_backtrack(self):
        # Rotate the profile in its section plane, not just about the ray.
        trace = replace(
            self.trace, frame=RotationFrame("tilt", axis=(0, 1, 0)), max_backtrack_mm=0
        )
        for angle in (-60, 30, 88):
            world = {"part": self.model.rotate(b.Axis.Y, angle).wrapped}
            self.assertTrue(check_trace(trace, world, {"tilt": angle})["passed"])

    def test_missing_station_and_off_center_narrow_rise(self):
        step = self.model.fuse(box(0.12, 5, 2, (3.19, 0, 2)))
        data = check_trace(self.trace, {"part": step.wrapped})
        self.assertTrue(data["grids"][1]["passed"])
        self.assertFalse(data["grids"][0]["passed"])
        self.assertFalse(data["passed"])
        short = box(9, 5, 3)
        data = check_trace(self.trace, {"part": short.wrapped})
        self.assertEqual(data["unresolved"], 3)
        self.assertFalse(data["passed"])

    def test_validation(self):
        for kw in (
            dict(count=True),
            dict(count=4),
            dict(window_mm=0.5),
            dict(ray=(1, 0, 0)),
            dict(max_backtrack_mm=-1),
            dict(max_turn_deg=float("nan")),
            dict(end=(float("inf"), 1, 1)),
        ):
            with self.assertRaises(ValueError):
                replace(self.trace, **kw).validate()
        for s in (
            Section("bad", self.ray),
            Section("bad", self.ray, min_mm=2, max_mm=1),
            Section("bad", replace(self.ray, kind="clear"), min_mm=0),
            Section("bad", replace(self.ray, kind="unknown"), min_mm=1),
            Section("bad", self.ray, min_mm=float("nan")),
        ):
            with self.assertRaises(ValueError):
                s.validate()

    def test_step_partial_cap_and_hole_control(self):
        def labels(model, name):
            f = self.root / (name + ".step")
            b.export_step(model, str(f))
            with contextlib.redirect_stdout(io.StringIO()):
                inspect(f, self.root / name)
            with (self.root / name / "lands.csv").open(newline="") as source:
                return [r["reason"] for r in csv.DictReader(source)]

        post = b.Solid.make_cylinder(2, 5).translate((5, 2.5, -1))
        split = post.cut(box(5, 6, 8, (5, 0, -2)))
        self.assertTrue(any("arc_and_line" in t for t in labels(split, "cap")))
        self.assertFalse(
            any("arc_and_line" in t for t in labels(self.model.cut(post), "bore"))
        )
        self.assertTrue(any("strip" in t for t in labels(box(12, 1, 2), "strip")))
        rounded = b.fillet(self.model.edges().filter_by(b.Axis.Z), 0.4)
        self.assertTrue(any("rounded_end" in t for t in labels(rounded, "rounded")))

    def test_archived_run_compare_replay_and_contract_mismatch(self):
        bad, good = self.root / "bad", self.root / "good"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(run(EXAMPLE / "broken.py", bad))
            self.assertTrue(run(EXAMPLE / "study.py", good))
        stats = compare(bad, good)["stages"]
        for stage in ("sections", "traces"):
            self.assertEqual(len(stats[stage]["repaired"]), 3)
            self.assertEqual(len(compare(good, bad)["stages"][stage]["lost"]), 3)
        check = replay_nominal(bad, good)
        self.assertEqual(
            set(check["parent"]["failed"]), {"roof", "level", "passage", "top"}
        )
        self.assertTrue(check["candidate_passed"])
        plan, report = good / "plan.json", good / "report.json"
        p, r = json.loads(plan.read_bytes()), json.loads(report.read_bytes())
        p["sections"][0]["min_mm"] = 2.1
        plan.write_text(json.dumps(p))
        r["plan_sha256"] = digest(plan)
        report.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError, "Unmatched study sections"):
            compare(bad, good)
        self.assertFalse(replay_nominal(bad, good)["candidate_passed"])
        row = r["results"][0]
        row["trace_checks"].clear()
        report.write_text(json.dumps(r))
        (good / "nominal/result.json").write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError, "Inconsistent traces"):
            load(good)
