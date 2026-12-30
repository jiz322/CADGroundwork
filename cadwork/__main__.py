"""Start a design brief, plan an assembly edit, or test a CAD model."""

import argparse
import json
from pathlib import Path
from importlib.resources import files
from . import __version__
from . import solidworks


def start_project(folder, goal=None):
    templates = files("cadwork").joinpath("templates")
    content = {
        name: templates.joinpath(name).read_text(encoding="utf-8")
        for name in ("BRIEF.md", "AGENTS.md")
    }
    if goal is not None:
        if not goal.strip():
            raise ValueError("Give the goal in one or more sentences")
        content["BRIEF.md"] = content["BRIEF.md"].replace(
            "[Describe the job this design must do.]", goal.strip(), 1
        )
    folder.mkdir(parents=True)
    for name, text in content.items():
        with (folder / name).open("x", encoding="utf-8") as stream:
            stream.write(text)
    print(
        f"Edit {folder / 'BRIEF.md'} and ask your agent to follow {folder / 'AGENTS.md'}."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"CADGroundwork {__version__}"
    )
    actions = parser.add_subparsers(dest="action", required=True)
    create = actions.add_parser(
        "init", help="start a human brief and agent instructions"
    )
    create.add_argument("folder", type=Path, help="new directory")
    create.add_argument("--goal", help="your design request in plain language")
    sw = actions.add_parser(
        "solidworks", help="inspect an assembly or propose changes offline"
    )
    solidworks.configure(sw)
    for key, help_text in (
        ("run", "rebuild and measure every edit in a Python study"),
        ("inspect", "scan one STEP occurrence for geometric review"),
    ):
        p = actions.add_parser(key, help=help_text)
        p.add_argument("input", type=Path)
        p.add_argument("output", type=Path, help="new directory")
    comparison = actions.add_parser(
        "compare", help="compare two runs with identical checks"
    )
    comparison.add_argument("parent", type=Path)
    comparison.add_argument("candidate", type=Path)
    replay = actions.add_parser(
        "replay", help="measure both nominal STEP designs against the later order"
    )
    replay.add_argument("parent", type=Path)
    replay.add_argument("candidate", type=Path)
    args = parser.parse_args()
    if args.action == "init":
        try:
            start_project(args.folder, args.goal)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        return 0
    if args.action == "solidworks":
        return solidworks.execute(sw, args)
    if args.action == "replay":
        from .replay import replay_nominal

        result = replay_nominal(args.parent, args.candidate)
        print(json.dumps(result, indent=2, allow_nan=False))
        return int(not result["candidate_passed"])
    if args.action == "compare":
        from .compare import compare

        result = compare(args.parent, args.candidate)
        print(json.dumps(result, indent=2))
        return int(any(s["lost"] or s["failed"] for s in result["stages"].values()))
    if args.action == "run":
        from .runner import run

        return 0 if run(args.input, args.output) else 1
    from .inspection import inspect

    inspect(args.input, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
