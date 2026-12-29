"""Match identical probes, signed cases and fit limits before counting improvements."""

from pathlib import Path
import json
from .geometry import digest
from .study import check_names

STAGES = ("regeneration", "dimensions", "fit")


def load(folder):
    folder = Path(folder)
    plan_path = folder / "plan.json"
    report = json.loads((folder / "report.json").read_bytes())
    if digest(plan_path) != report["plan_sha256"] or not report["inputs_unchanged"]:
        raise ValueError("Plan digest mismatch or inputs changed during run")
    plan = json.loads(plan_path.read_bytes())
    check_names(plan["cases"])
    rows = {}
    for row in report["results"]:
        name = row["case"]
        if (
            name in rows
            or name not in plan["cases"]
            or row["delta_mm"] != plan["cases"][name]
        ):
            raise ValueError(f"Unexpected, changed or repeated case {name}")
        if json.loads((folder / name / "result.json").read_bytes()) != row:
            raise ValueError(f"Case differs from register: {name}")
        check_names(row["parts"])
        for key, part in row["parts"].items():
            if digest(folder / name / (key + ".step")) != part["sha256"]:
                raise ValueError(f"Changed STEP: {name}/{key}")
        rows[name] = row
    if rows.keys() != plan["cases"].keys() or "nominal" not in rows:
        raise ValueError("Incomplete case coverage")
    return plan, rows


def compare(before, after):
    old, a = load(before)
    new, b = load(after)
    for key in ("units", "dimensions", "probes", "interfaces", "cases"):
        if old[key] != new[key]:
            raise ValueError(f"Unmatched study {key}")
    result = {}
    for stage in STAGES:
        repaired = [k for k in a if a[k][stage] == "fail" and b[k][stage] == "pass"]
        lost = [k for k in a if a[k][stage] == "pass" and b[k][stage] != "pass"]
        failed = [k for k in b if b[k][stage] == "fail"]
        unassessed = [k for k in b if b[k][stage] == "unassessed"]
        result[stage] = dict(
            parent_pass=sum(r[stage] == "pass" for r in a.values()),
            candidate_pass=sum(r[stage] == "pass" for r in b.values()),
            repaired=repaired,
            lost=lost,
            failed=failed,
            unassessed=unassessed,
        )
    return dict(
        cases=len(a),
        stages=result,
        release="hold",
        changed_environment=[
            k for k in ("python", "build123d", "ocp", "engine") if old[k] != new[k]
        ],
    )
