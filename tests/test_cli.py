"""Run the agent entry points without the CAD kernel or a native session."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class EntryPoints(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-S", "-m", "cadwork", *args],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
        )

    def test_start_and_preserve_brief(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "test assembly"
            goal = "Keep both washers on the plate."
            started = self.cli("init", folder, "--goal", goal)
            self.assertEqual(started.returncode, 0, started.stderr)
            brief = folder / "BRIEF.md"
            self.assertIn(goal, brief.read_text(encoding="utf-8"))
            guide = (folder / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("BRIEF.md", guide)
            self.assertIn("Plan the next iteration", guide)
            self.assertIn("cadgroundwork plan", guide)
            self.assertTrue((folder / "Feedback").is_dir())
            self.assertFalse((folder / "experiments").exists())
            brief.write_text("human edits", encoding="utf-8")
            self.assertEqual(self.cli("init", folder).returncode, 2)
            self.assertEqual(brief.read_text(encoding="utf-8"), "human edits")

    def test_no_silent_empty_goal(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "part"
            self.assertEqual(self.cli("init", folder, "--goal", " ").returncode, 2)
            self.assertFalse(folder.exists())
            self.assertEqual(self.cli("init", folder).returncode, 0)
            self.assertIn(
                "Describe the job", (folder / "BRIEF.md").read_text(encoding="utf-8")
            )

    def test_offline_version_matches_package(self):
        import tomllib

        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"]
        output = self.cli("--version")
        self.assertEqual(output.returncode, 0, output.stderr)
        self.assertEqual(output.stdout.strip(), f"CADGroundwork {version}")

    def test_offline_plan(self):
        command = (
            "solidworks",
            "plan",
            "examples/solidworks/scan.json",
            "examples/solidworks/controls.json",
        )
        ok = self.cli(*command, "span=82")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(len(json.loads(ok.stdout)["edits"]), 2)
        bad = self.cli(*command, "span=90")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("Invalid limits", bad.stderr)
