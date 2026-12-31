"""Start and plan private projects offline, from outside the source checkout."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class Start(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name).resolve()
        self.active = self.workspace / "local/active.txt"

    def cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-m", "cadwork", *args],
            cwd=self.workspace,
            env={**os.environ, "PYTHONPATH": str(ROOT)},
            text=True,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        if not status:
            return json.loads(result.stdout)

    def test_start_without_arguments_and_continue_the_active_project(self):
        (self.workspace / "unrelated.step").write_bytes(b"unrequested")
        for name in ("project-001", "project-002"):
            started = self.cli("start")
            folder = self.workspace / "local" / name
            self.assertEqual(Path(started["project"]), folder)
            self.assertEqual(started["references"], [])
            self.assertEqual(
                self.active.read_text(encoding="utf-8").strip(), f"local/{name}"
            )
            for filename in ("AGENTS.md", "BRIEF.md"):
                self.assertTrue((folder / filename).is_file())
            for dirname in ("Feedback", "reference"):
                self.assertTrue((folder / dirname).is_dir())
            self.assertFalse(any((folder / "reference").iterdir()))
        (folder / "reference/roller.STEP").write_bytes(b"new input")
        plan = self.cli("plan")
        self.assertEqual(Path(plan["project"]), folder)
        self.assertEqual(plan["next"], "experiments/001")
        self.assertEqual(plan["references"], ["reference/roller.STEP"])

    def test_only_selected_design_inputs_are_copied(self):
        goal = "Keep the mounting holes fixed."
        (self.workspace / "marked views/side").mkdir(parents=True)
        selected = ["plate.stp", "marked views/side/pin.STEP", "marked views/seat.png"]
        for name in selected:
            (self.workspace / name).write_bytes(name.encode() + b"\x00\xff")
        (self.workspace / "other.step").touch()
        (self.workspace / "marked views/study.py").write_text(
            "from pathlib import Path\nPath(__file__).with_suffix('.ran').touch()",
            encoding="utf-8",
        )
        started = self.cli(
            "start",
            "plate",
            "--goal",
            goal,
            "--reference",
            "plate.stp",
            "--reference",
            "marked views",
        )
        project = self.workspace / "local/plate"
        self.assertEqual(Path(started["project"]), project)
        self.assertIn(goal, (project / "BRIEF.md").read_text(encoding="utf-8"))
        expected = [f"reference/{name}" for name in selected]
        self.assertCountEqual(started["references"], expected)
        self.assertCountEqual(self.cli("plan")["references"], expected)
        copied = (project / "reference").rglob("*")
        self.assertCountEqual(
            [p.relative_to(project).as_posix() for p in copied if p.is_file()], expected
        )
        for name in selected:
            self.assertEqual(
                (project / "reference" / name).read_bytes(),
                (self.workspace / name).read_bytes(),
            )
        self.assertFalse(any(self.workspace.rglob("*.ran")))

    def test_failed_start_leaves_no_partial_project_and_preserves_selection(self):
        self.cli("start", "existing")
        self.cli("start", "current")
        for name in ("empty", "scripts", "second"):
            (self.workspace / name).mkdir()
        for name in ("scripts/build.py", "plate.step", "second/PLATE.STEP"):
            (self.workspace / name).touch()

        def snapshot():
            return {
                path: path.read_bytes() if path.is_file() else None
                for path in self.workspace.rglob("*")
            }

        before = snapshot()
        for args in (
            ("existing",),
            ("../outside",),
            ("active.txt",),
            ("CON",),
            ("sub\\folder",),
            ("new", "--goal", " "),
            ("new", "--reference", "plate.step", "--reference", "missing.stp"),
            ("new", "--reference", "empty"),
            ("new", "--reference", "scripts"),
            ("new", "--reference", "scripts/build.py"),
            ("new", "--reference", "plate.step", "--reference", "second/PLATE.STEP"),
        ):
            with self.subTest(args=args):
                self.cli("start", *args, status=2)
                self.assertEqual(snapshot(), before)

    def test_linked_reference_cannot_import_files_from_another_folder(self):
        original = self.workspace / "other.step"
        original.write_bytes(b"unselected")
        drop = self.workspace / "incoming"
        drop.mkdir()
        try:
            (drop / "linked.step").symlink_to(original)
        except OSError as exc:
            self.skipTest(f"File links unavailable: {exc}")
        self.cli("start", "--reference", drop, status=2)
        self.assertFalse(self.active.exists())
        self.assertFalse((self.workspace / "local/project-001").exists())
