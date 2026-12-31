"""Find the evidence for a planning conversation without running a study."""

import json
from pathlib import Path
import re

from .projects import reference_files


PROJECT_FILES = (
    "AGENTS.md",
    "START_HERE.md",
    "BRIEF.md",
    "objective.md",
    "memory.md",
    "HANDOFF.md",
    "README.md",
    "results.md",
    "round.md",
)
ROUND_FILES = (
    "HANDOFF.md",
    "README.md",
    "decision.txt",
    "results.md",
    "review_result.json",
    "questions.md",
    "independent/README.md",
    "review.json",
)


def _is_project(folder):
    return (
        (folder / "BRIEF.md").is_file()
        or (folder / "objective.md").is_file()
        or (folder / "experiments").is_dir()
    )


def _project(folder):
    root = folder.resolve(strict=True)
    if _is_project(root):
        return root
    local = root / "local"
    active = local / "active.txt"
    if active.is_file():
        target = active.read_text(encoding="utf-8-sig").strip()
        if not target or "\n" in target or not _is_project(root / target):
            raise ValueError(f"Expected one valid project path in {active}")
        return (root / target).resolve(strict=True)
    choices = []
    if local.is_dir():
        choices = sorted(p for p in local.iterdir() if p.is_dir() and _is_project(p))
    if len(choices) == 1:
        return choices[0].resolve(strict=True)
    if choices:
        names = ", ".join(p.name for p in choices)
        raise ValueError(
            f"Choose a project with 'plan PROJECT'. Found in local/: {names}"
        )
    raise ValueError(
        f"No project in {root}. Give a project folder or use 'init' first."
    )


def _latest(root):
    history = root / "experiments"
    numbered = {}
    if history.exists():
        for path in history.iterdir():
            if not re.fullmatch(r"[0-9]+", path.name):
                continue
            if not path.is_dir() or path.resolve() != path:
                raise ValueError(f"Expected a regular iteration directory at {path}")
            number = int(path.name)
            if number in numbered:
                raise ValueError(
                    f"Ambiguous iterations: {path.name} and {numbered[number].name}"
                )
            numbered[number] = path
    if not numbered:
        return None, "001"
    last = max(numbered)
    parent = numbered[last]
    return parent, str(last + 1).zfill(len(parent.name))


def _natural(name):
    return [
        int(s) if i % 2 else s.casefold()
        for i, s in enumerate(re.split(r"([0-9]+)", name))
    ]


def _check_path(path):
    if path.resolve(strict=True) != path:
        raise ValueError(f"Check linked evidence before planning: {path}")


def _attachments(directory):
    _check_path(directory)
    for path in directory.iterdir():
        if path.name.startswith(".") or path.name.casefold() in {
            "thumbs.db",
            "desktop.ini",
        }:
            continue
        if path.is_dir():
            yield from _attachments(path)
        elif path.is_file():
            _check_path(path)
            yield path


def _documents(folder, names, root):
    for name in names:
        path = folder / name
        if path.is_file():
            _check_path(path)
            yield path.relative_to(root).as_posix()


def _feedback(folder, root):
    """Keep every attachment, grouping only equal stems in the same directory."""
    groups = {}
    for base in (folder / "final", folder):
        if not base.is_dir():
            continue
        for directory in base.iterdir():
            if directory.name.casefold() != "feedback" or not directory.is_dir():
                continue
            for file in _attachments(directory):
                relative = file.relative_to(root)
                groups.setdefault(relative.with_suffix("").as_posix(), []).append(
                    relative.as_posix()
                )
    return [sorted(groups[k]) for k in sorted(groups, key=lambda k: (_natural(k), k))]


def _check_parent(parent, feedback):
    review = parent / "review_result.json"
    if review.is_file():
        data = json.loads(review.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError(f"Expected a review object in {review}")
        if "record" in data:
            if data["record"] != "complete":
                raise ValueError(
                    f"Iteration {parent.name} has an incomplete review. Check {review}"
                )
            return
    if feedback:
        return
    for name in ("HANDOFF.md", "results.md"):
        path = parent / name
        if path.is_file() and path.read_text(encoding="utf-8-sig").strip():
            return
    raise ValueError(
        f"Iteration {parent.name} may be unfinished. Confirm its status before advancing. "
        "Expected a handoff, results, a complete review or designer feedback."
    )


def planning_context(folder: Path):
    """Return paths for the agent to inspect. A parent is never a release decision."""
    root = _project(folder)
    parent, number = _latest(root)
    feedback = _feedback(parent or root, root)
    references = root / "reference"
    inputs = (
        sorted(p.relative_to(root).as_posix() for p in reference_files(references))
        if references.is_dir()
        else []
    )
    read = list(_documents(root, PROJECT_FILES, root))
    warnings = []
    if parent:
        read.extend(_documents(parent, ROUND_FILES, root))
        _check_parent(parent, feedback)
    if not feedback:
        warnings.append(
            "No current feedback. Use the brief and open issues. Do not reuse old requests."
        )
    prior_plan = f"studies/{number}_preflight/plan.md"
    if (root / prior_plan).is_file():
        _check_path(root / prior_plan)
        read.append(prior_plan)
        warnings.append(
            "Review the existing plan for this iteration before proposing changes."
        )
    return {
        "mode": "plan_only",
        "project": str(root),
        "parent": parent.relative_to(root).as_posix() if parent else None,
        "next": f"experiments/{number}",
        "read": read,
        "references": inputs,
        "feedback": feedback,
        "warnings": warnings,
    }
