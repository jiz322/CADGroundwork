"""Offline checks for the SOLIDWORKS snapshot and edit proposals."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from cadwork.solidworks import plan, read, snapshot_id, unique

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "solidworks"


class ParameterTests(unittest.TestCase):
    def setUp(self):
        self.scan = read(EXAMPLE / "scan.json")
        self.controls = read(EXAMPLE / "controls.json")
        self.spec = self.controls["parameters"]["span"]

    def test_dry_run_with_shared_part(self):
        before = deepcopy(self.scan)
        for mm in (75, 82.5, 85):
            result = plan(self.scan, self.controls, {"span": mm})
            self.assertEqual(result["status"], "proposal_only")
            self.assertEqual(result["fit"], "unassessed")
            self.assertEqual(result["release"], "hold")
            rail, panel = result["edits"]
            self.assertEqual(rail["occurrences"], ["rail-1", "rail-2"])
            self.assertEqual(panel["occurrences"], ["panel-1"])
            self.assertEqual([r["to_mm"] for r in result["edits"]], [mm, mm])
        self.assertEqual(self.scan, before)

    def test_bad_inputs(self):
        for change in (
            {},
            {"pitch": 80},
            {"span": True},
            {"span": 86},
            {"span": 74},
            {"span": float("nan")},
            {"span": float("inf")},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan(self.scan, self.controls, change)
        with self.assertRaises(ValueError):
            json.loads('{"span": 76, "span": 77}', object_pairs_hook=unique)

    def test_review_all_owners(self):
        for field, value in (
            ("file", "other.sldprt"),
            ("configuration", "alternate"),
            ("occurrences", ["rail-1"]),
            ("occurrences", []),
            ("dimension", "D2@Outline"),
        ):
            controls = deepcopy(self.controls)
            controls["parameters"]["span"]["targets"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                plan(self.scan, controls, {"span": 81})
        self.controls["parameters"]["other"] = self.spec
        with self.assertRaisesRegex(ValueError, "multiple owners"):
            plan(self.scan, self.controls, {"span": 81})

    def test_review_new_snapshot(self):
        self.scan["documents"][1]["sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "exact scan"):
            plan(self.scan, self.controls, {"span": 81})

    def test_repinning_does_not_clear_blockers(self):
        for issue in (
            "unresolved",
            "dirty",
            "needs rebuild",
            "equations",
            "angle",
            "read-only",
            "driven",
            "changed value",
            "ambiguous",
            "missing",
        ):
            scan = deepcopy(self.scan)
            root, part, _ = scan["documents"]
            dim = part["dimensions"][0]
            if issue == "unresolved":
                scan["unresolved"].append({"occurrence": "hidden-1"})
            elif issue == "dirty":
                part["dirty"] = True
            elif issue == "needs rebuild":
                root["blockers"].append(issue)
            elif issue == "equations":
                part["blockers"].append(issue)
            elif issue == "angle":
                dim["unit"] = "rad"
            elif issue == "read-only":
                dim["blockers"].append(issue)
            elif issue == "driven":
                dim["driven_state"] = 1
            elif issue == "changed value":
                dim["value"] += 0.01
            elif issue == "ambiguous":
                part["dimensions"].append(deepcopy(dim))
            else:
                part["dimensions"].clear()
            controls = dict(self.controls, scan_sha256=snapshot_id(scan))
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                plan(scan, controls, {"span": 81})
