"""Start a design, prepare an iteration plan, or test a CAD model."""

import argparse
import json
from pathlib import Path
from . import __version__
from . import solidworks
from .projects import create_project, start_project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"CADGroundwork {__version__}"
    )
    actions = parser.add_subparsers(dest="action", required=True)
    start = actions.add_parser(
        "start", help="create and select a new project under local/"
    )
    start.add_argument(
        "name", nargs="?", help="folder name (default: next project-NNN)"
    )
    start.add_argument("--goal", help="the designer's request")
    start.add_argument(
        "--reference",
        type=Path,
        action="append",
        default=[],
        help="copy a CAD file, drawing or design folder (repeat for more inputs)",
    )
    create = actions.add_parser(
        "init", help="start a human brief and agent instructions"
    )
    create.add_argument("folder", type=Path, help="new directory")
    create.add_argument("--goal", help="your design request in plain language")
    plan = actions.add_parser(
        "plan",
        help="list the next iteration, evidence and feedback for your agent (read-only)",
    )
    plan.add_argument(
        "project",
        type=Path,
        nargs="?",
        default=Path.cwd(),
        help="project or workspace (default: current directory)",
    )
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
    if args.action == "start":
        try:
            result = start_project(Path.cwd(), args.name, args.goal, args.reference)
        except (OSError, ValueError) as exc:
            start.error(str(exc))
        print(json.dumps(result, indent=2))
        return 0
    if args.action == "plan":
        from .planning import planning_context

        try:
            print(json.dumps(planning_context(args.project), indent=2))
        except (ValueError, OSError) as exc:
            plan.error(str(exc))
        return 0
    if args.action == "init":
        try:
            create_project(args.folder, args.goal)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(f'Open {args.folder} with your agent and ask "Plan the next iteration."')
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
