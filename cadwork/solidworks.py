"""Inspect an open SOLIDWORKS assembly or plan named, equal-length edits offline."""

import argparse
import hashlib
import json
from pathlib import Path

from .study import check_names, finite


def snapshot_id(scan):
    data = json.dumps(scan, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def target_row(scan, target, nominal):
    if set(target) != {"file", "configuration", "dimension", "occurrences"}:
        raise ValueError("Specify file, configuration, dimension and occurrences")
    docs = [
        d
        for d in scan["documents"]
        if (d["file"], d["configuration"]) == (target["file"], target["configuration"])
    ]
    if len(docs) != 1:
        raise ValueError(f"Missing or ambiguous owner: {target}")
    doc = docs[0]
    if doc["kind"] != "part" or doc["blockers"]:
        raise ValueError(f"Blocked owner {doc['file']}: {doc['blockers']}")
    names = target["occurrences"]
    if (
        not isinstance(names, list)
        or not names
        or len(names) != len(set(names))
        or sorted(names) != sorted(o["name"] for o in doc["occurrences"])
    ):
        raise ValueError(f"Review every linked occurrence of {doc['file']}")
    matches = [d for d in doc["dimensions"] if d["name"] == target["dimension"]]
    if (
        len(matches) != 1
        or matches[0]["blockers"]
        or matches[0]["unit"] != "mm"
        or matches[0]["driven_state"] != 2
    ):
        raise ValueError(f"Missing, ambiguous or blocked length: {target}")
    value = matches[0]["value"]
    if not finite(value) or abs(value - nominal) > 1e-7:
        raise ValueError(f"Unexpected nominal for {target}: {value}")
    return dict(target, from_mm=value, source_sha256=doc["sha256"])


def plan(scan, controls, changes):
    """Resolve reviewed groups. Never connect to a CAD session or mutate the scan."""
    if set(controls) != {"scan_sha256", "parameters"}:
        raise ValueError("Specify scan_sha256 and parameters")
    if scan["format"] != "cadwork.sw.1" or snapshot_id(scan) != controls["scan_sha256"]:
        raise ValueError("Review the bindings against this exact scan")
    roots = [
        d
        for d in scan["documents"]
        if d["kind"] == "assembly"
        and d["file"] == scan["assembly"]
        and d["configuration"] == scan["configuration"]
    ]
    if len(roots) != 1:
        raise ValueError("Expected one assembly in the scanned configuration")
    if scan["unresolved"] or any(d["dirty"] for d in scan["documents"]):
        raise ValueError("Incomplete or unsaved assembly. Resolve it and rescan")
    for doc in scan["documents"]:
        if doc["blockers"] and (
            doc["kind"] == "assembly" or "needs rebuild" in doc["blockers"]
        ):
            raise ValueError(
                f"Blocked assembly context {doc['file']}: {doc['blockers']}"
            )
    parameters = controls["parameters"]
    check_names(parameters)
    if not changes or not set(changes) <= set(parameters):
        raise ValueError("Provide one or more known parameters")
    claimed = set()
    edits = []
    for name, spec in parameters.items():
        if set(spec) != {"min_mm", "nominal_mm", "max_mm", "targets"}:
            raise ValueError(f"Unexpected parameter fields for {name}")
        low, nominal, high = spec["min_mm"], spec["nominal_mm"], spec["max_mm"]
        value = changes.get(name, nominal)
        if (
            not all(map(finite, (low, nominal, high, value)))
            or not 0 < low <= nominal <= high
            or low == high
            or not low <= value <= high
            or not spec["targets"]
        ):
            raise ValueError(f"Invalid limits, value or targets for {name}")
        for target in spec["targets"]:
            row = target_row(scan, target, nominal)
            key = row["file"], row["configuration"], row["dimension"]
            if key in claimed:
                raise ValueError(f"Dimension has multiple owners: {key}")
            claimed.add(key)
            if name in changes:
                edits.append(dict(row, parameter=name, to_mm=value))
    return dict(
        assembly=scan["assembly"],
        configuration=scan["configuration"],
        scan_sha256=controls["scan_sha256"],
        edits=edits,
        status="proposal_only",
        rebuild="unassessed",
        fit="unassessed",
        release="hold",
    )


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def configure(parser):
    actions = parser.add_subparsers(dest="sw_action", required=True)
    scan = actions.add_parser(
        "scan", help="read the active assembly into a new JSON file"
    )
    scan.add_argument("assembly", type=Path)
    scan.add_argument("output", type=Path)
    scan.add_argument(
        "--pid", type=int, help="required if multiple sessions are running"
    )
    propose = actions.add_parser(
        "plan", help="print the native dimensions for a proposed change"
    )
    propose.add_argument("scan", type=Path)
    propose.add_argument("controls", type=Path)
    propose.add_argument("changes", nargs="+", metavar="parameter=mm")


def execute(parser, args):
    try:
        if args.sw_action == "scan":
            from .sw_native import inspect_active

            if args.output.suffix.lower() != ".json":
                raise ValueError("Choose a new .json file")
            data = inspect_active(args.assembly.resolve(strict=True), args.pid)
            raw = json.dumps(data, indent=2, allow_nan=False)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(raw + "\n")
            docs = data["documents"]
            print(
                json.dumps(
                    dict(
                        scan_sha256=snapshot_id(data),
                        documents=len(docs),
                        occurrences=sum(len(d["occurrences"]) for d in docs),
                        dimensions=sum(len(d["dimensions"]) for d in docs),
                        blocked_or_unsaved=[
                            d["file"] for d in docs if d["blockers"] or d["dirty"]
                        ],
                        unresolved=len(data["unresolved"]),
                    ),
                    indent=2,
                )
            )
        else:
            changes = unique(
                (key, float(value))
                for key, value in (part.split("=", 1) for part in args.changes)
            )
            result = plan(read(args.scan), read(args.controls), changes)
            print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, ImportError) as exc:
        parser.error(str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    configure(parser)
    execute(parser, parser.parse_args())


if __name__ == "__main__":
    main()
