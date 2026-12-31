"""Exercise the planning workflow without a CAD install or project execution."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class Planning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "test fixture"
        self.project.mkdir()

    def put(self, name, text="Review the bearing seat."):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def plan(self, status=0):
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-m", "cadwork", "plan", self.project],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        if not status:
            return json.loads(result.stdout)

    def snapshot(self):
        return {
            p.relative_to(self.project): p.read_bytes() if p.is_file() else None
            for p in self.project.rglob("*")
        }

    def test_first_iteration_from_brief(self):
        self.put("BRIEF.md")
        self.put("Feedback/seat.png")
        context = self.plan()
        self.assertIsNone(context["parent"])
        self.assertEqual(context["next"], "experiments/001")
        self.assertIn("BRIEF.md", context["read"])
        self.assertEqual(context["feedback"], [["Feedback/seat.png"]])

    def test_latest_feedback_and_context_are_read_only(self):
        parent = "experiments/009"
        read = [
            "objective.md",
            "AGENTS.md",
            "memory.md",
            f"{parent}/questions.md",
            f"{parent}/decision.txt",
        ]
        for name in read:
            self.put(name)
        self.put(f"{parent}/review_result.json", '{"record":"complete"}')
        self.put(
            "study.py",
            "from pathlib import Path\n"
            "Path(__file__).with_suffix('.ran').touch()\n"
            "raise RuntimeError('Planning executed study.py')\n",
        )
        final = f"{parent}/final/feedback"
        self.put(f"{final}/10.png")
        self.put(f"{final}/2.txt")
        self.put(f"{final}/2.png")
        self.put(f"{parent}/Feedback/2.txt")
        self.put("experiments/8/Feedback/old.txt")
        self.put("Feedback/original.txt")
        before = self.snapshot()
        context = self.plan()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(context["parent"], parent)
        self.assertEqual(context["next"], "experiments/010")
        for name in [*read, f"{parent}/review_result.json"]:
            self.assertIn(name, context["read"])
        groups = [sorted(group) for group in context["feedback"]]
        pair = [f"{final}/2.png", f"{final}/2.txt"]
        image = [f"{final}/10.png"]
        self.assertCountEqual(groups, [pair, image, [f"{parent}/Feedback/2.txt"]])
        self.assertLess(groups.index(pair), groups.index(image))

    def test_completed_round_without_feedback_does_not_reuse_old_requests(self):
        self.put("experiments/099/Feedback/old.txt")
        self.put("experiments/100/review_result.json", '{"record":"complete"}')
        self.put("experiments/100/Feedback/.archive/earlier.txt")
        self.put("experiments/100/Feedback/Thumbs.db")
        context = self.plan()
        self.assertEqual(context["parent"], "experiments/100")
        self.assertEqual(context["feedback"], [])
        self.assertTrue(context["warnings"])

    def test_in_progress_round_cannot_be_skipped(self):
        self.put("experiments/001/results.md")
        self.assertEqual(self.plan()["parent"], "experiments/001")
        self.put("experiments/002/HANDOFF.md", " ")
        self.plan(status=2)
        self.put("experiments/002/HANDOFF.md")
        self.assertEqual(self.plan()["parent"], "experiments/002")
        self.put("experiments/002/Feedback/new.txt")
        self.put("experiments/002/review_result.json", '{"record":"incomplete"}')
        self.plan(status=2)

    def test_duplicate_round_number_is_ambiguous(self):
        self.put("experiments/7/results.md")
        self.put("experiments/007/results.md")
        self.plan(status=2)

    def test_linked_evidence_requires_review(self):
        self.put("experiments/003/HANDOFF.md")
        linked = self.project / "experiments/004/HANDOFF.md"
        linked.parent.mkdir()
        try:
            linked.symlink_to(self.project / "experiments/003/HANDOFF.md")
        except OSError as exc:
            self.skipTest(f"File links unavailable: {exc}")
        self.plan(status=2)

    def test_choose_only_unambiguous_local_project(self):
        self.put("local/plate/objective.md")
        self.put("local/plate/experiments/001/final/Feedback/view.png")
        self.put("local/notes/README.md")
        context = self.plan()
        self.assertEqual(Path(context["project"]), self.project / "local/plate")
        self.assertEqual(context["parent"], "experiments/001")
        self.put("local/shaft/BRIEF.md")
        self.plan(status=2)

    def test_workspace_default_is_explicit_and_never_falls_back_if_stale(self):
        self.put("local/plate/BRIEF.md")
        self.put("external fixture/BRIEF.md")
        self.put("local/active.txt", "external fixture\n")
        context = self.plan()
        self.assertEqual(Path(context["project"]), self.project / "external fixture")
        self.put("local/active.txt", "no longer here")
        self.plan(status=2)

    def test_held_review_and_existing_plan(self):
        self.put("experiments/9/HANDOFF.md")
        self.put(
            "experiments/10/review_result.json",
            '{"record":"complete","decisions":{"a":"hold"},"hardware_release":false}',
        )
        self.put("studies/11_preflight/plan.md")
        context = self.plan()
        self.assertEqual(context["mode"], "plan_only")
        self.assertEqual(context["parent"], "experiments/10")
        self.assertEqual(context["next"], "experiments/11")
        self.assertIn("studies/11_preflight/plan.md", context["read"])
        self.put("experiments/10/review_result.json", "{")
        self.plan(status=2)
