"""Use actual OCCT booleans and STEP exchange, including counterexamples."""

import contextlib
from dataclasses import replace
import io
import json
import hashlib
from pathlib import Path
import tempfile
import unittest

import build123d as b
from cadwork import Dimension, Probe, Study, symmetric_cases
from cadwork.compare import compare
from cadwork.features import select
from cadwork.geometry import crossing, validate
from cadwork.inspection import inspect
from cadwork.runner import run, trial

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "seat"


def cube(values):
    return {"base": b.Solid.make_box(2, 2, values["height"])}


def specimen():
    return Study(
        {"height": Dimension(2, 0.4)},
        symmetric_cases({"height": 0.25}),
        (
            Probe("top", "base", (1, 1, 1.5), (1, 1, 2.5), 0.5, {"height": 1}),
            Probe("foot", "base", (1, 1, -0.5), (1, 1, 0.5), 0.5),
        ),
        (),
        cube,
    )


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def test_contract(self):
        study = specimen()
        study.validate()
        for changes in (
            {},
            {"bad": {}},
            {"bad": {"other": 0.2}},
            {"bad": {"height": True}},
            {"bad": {"height": float("nan")}},
            {"bad": {"height": 0.41}},
            {"../bad": {"height": 0.1}},
            {"nominal": {"height": 0.1}},
        ):
            with self.subTest(case=changes), self.assertRaises(ValueError):
                replace(study, cases=changes).validate()
        for probes in (study.probes[:1], study.probes[1:], study.probes * 2):
            with self.assertRaises(ValueError):
                replace(study, probes=probes).validate()

    def test_no_motion_or_missing_body(self):
        for key, builder in (
            ("stuck", lambda v: cube({"height": 2})),
            ("absent", lambda v: {}),
        ):
            study = replace(specimen(), build=builder)
            row = trial(study, key, {"height": 0.25}, self.out / key)
            self.assertEqual(row["regeneration"], "fail" if key == "absent" else "pass")
            self.assertEqual(
                row["dimensions"], "unassessed" if key == "absent" else "fail"
            )
            self.assertEqual(row["fit"], "unassessed")
            self.assertEqual(row["release"], "hold")

    def test_successors_can_use_the_same_helper_name(self):
        for name, height, expected in [
            ("first", "v['h']", True),
            ("next", "42", False),
        ]:
            src = self.out / name
            src.mkdir()
            (src / "local_builder.py").write_text(
                "from build123d import Solid\n"
                f"def make(v): return {{'box': Solid.make_box(2, 2, {height})}}\n"
            )
            script = src / "study.py"
            script.write_text(
                "from cadwork import Dimension, Probe, Study\n"
                "from local_builder import make\n"
                "study = Study({'h': Dimension(2, .5)}, {'s':{'h':.2}}, (\n"
                " Probe('top','box',(1,1,1),(1,1,3),1,{'h':1}),\n"
                " Probe('foot','box',(1,1,-1),(1,1,1),1)), (), make, ('local_builder.py',))"
            )
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run(script, src / "results"), expected)

    def test_multiple_crossings_and_solids(self):
        box = cube({"height": 2})["base"]
        with self.assertRaises(ValueError):
            crossing(box.wrapped, Probe("both", "base", (1, 1, -1), (1, 1, 3), 1))
        with self.assertRaises(ValueError):
            validate(
                b.Compound(children=[box, box.moved(b.Location((4, 0, 0)))]).wrapped
            )

    def test_ambiguous_and_changed_edges(self):
        shape = cube({"height": 2})["base"].wrapped
        t = dict(
            curve="LINE",
            support=["Plane", "Plane"],
            at=[1, 0, 2, 2],
            motion={},
            tangent=[1, 0, 0],
        )
        self.assertEqual(len(select(shape, [t], {})), 1)
        for targets in (
            [t, t],
            [dict(t, support=["Plane", "Cylinder"])],
            [dict(t, at=[1, 0, 3, 2])],
        ):
            with self.assertRaises(ValueError):
                select(shape, targets, {})
        with self.assertRaises(ValueError):
            select(shape, [t], {}, position_mm=3)

    def test_two_close_lines_with_different_supports(self):
        # A second block ends beside the first one. Its rounded corner adds
        # two cylinder/plane lines within the same search window.
        first = b.Solid.make_box(2, 2, 2)
        second = b.Solid.make_box(2, 2, 2, b.Plane((0, -2.01, 0)))
        (edge,) = [
            e
            for e in second.edges()
            if (e.center() - b.Vector(1, -0.01, 2)).length < 1e-6
        ]
        rounded = second.fillet(0.01, [edge])
        shape = b.Compound(children=[first, rounded])
        target = dict(
            curve="LINE",
            support=["Plane", "Plane"],
            at=[1, -0.009, 2, 2],
            tangent=[1, 0, 0],
            motion={},
        )
        (found,) = select(shape.wrapped, [target], {})
        self.assertAlmostEqual(b.Edge(found).center().Y, 0)
        with self.assertRaises(ValueError):
            select(shape.wrapped, [dict(target, support=["Cylinder", "Plane"])], {})

    def test_broken_and_fixed(self):
        bad = self.out / "broken"
        good = self.out / "fixed"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(run(EXAMPLE / "broken.py", bad))
            self.assertTrue(run(EXAMPLE / "study.py", good))
            inspect(good / "nominal/plate.step", self.out / "inspection")
        with self.assertRaises(FileExistsError):
            run(EXAMPLE / "study.py", good)
        report = compare(bad, good)
        self.assertEqual(report["cases"], 9)
        self.assertEqual(report["stages"]["fit"]["parent_pass"], 3)
        self.assertEqual(len(report["stages"]["fit"]["repaired"]), 6)
        self.assertEqual(report["stages"]["fit"]["candidate_pass"], 9)
        self.assertEqual(report["stages"]["dimensions"]["parent_pass"], 9)
        self.assertEqual(report["stages"]["regeneration"]["parent_pass"], 9)

        def fit(name):
            return json.loads((bad / name / "result.json").read_bytes())["interfaces"][
                "seating"
            ]

        self.assertAlmostEqual(fit("web_down")["gap_mm"], 0.2)
        self.assertEqual(fit("web_down")["overlap_mm3"], 0)
        self.assertGreater(fit("web_up")["overlap_mm3"], 10)
        # A different fit limit is not the same experiment, even with a new digest.
        plan_path = bad / "plan.json"
        old_plan = plan_path.read_bytes()
        old_report = (bad / "report.json").read_bytes()
        plan = json.loads(old_plan)
        plan["interfaces"][0]["max_gap"] = 0.5
        plan_path.write_text(json.dumps(plan), encoding="utf8")
        report = json.loads(old_report)
        report["plan_sha256"] = hashlib.sha256(plan_path.read_bytes()).hexdigest()
        (bad / "report.json").write_text(json.dumps(report), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Unmatched study interfaces"):
            compare(bad, good)
        plan_path.write_bytes(old_plan)
        (bad / "report.json").write_bytes(old_report)
        with (good / "nominal/plate.step").open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed STEP"):
            compare(bad, good)


if __name__ == "__main__":
    unittest.main()
