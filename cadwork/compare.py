"""Match identical probes, signed cases and fit limits before counting improvements."""

from pathlib import Path
import json
from .geometry import digest
from .study import check_names
from .runner import STAGES


def load(folder):
    folder = Path(folder)
    plan_path = folder / "plan.json"
    report = json.loads((folder / "report.json").read_bytes())
    if digest(plan_path) != report["plan_sha256"] or not report["inputs_unchanged"]:
        raise ValueError("Plan digest mismatch or inputs changed during run")
    plan = json.loads(plan_path.read_bytes())
    # v0.1 archives are millimetre studies without additional checks.
    for dimension in plan["dimensions"].values():
        dimension.setdefault("unit", "mm")
    for probe in plan["probes"]:
        probe.setdefault("frame", None)
    for key in ("surfaces", "rotations", "sections", "traces"):
        plan.setdefault(key, [])
    check_names(plan["cases"])
    rows = {}
    mixed = plan["units"] == "per_dimension"
    for row in report["results"]:
        name = row["case"]
        if (
            name in rows
            or name not in plan["cases"]
            or row["delta" if mixed else "delta_mm"] != plan["cases"][name]
        ):
            raise ValueError(f"Unexpected, changed or repeated case {name}")
        if json.loads((folder / name / "result.json").read_bytes()) != row:
            raise ValueError(f"Case differs from register: {name}")
        for stage, key in (
            ("surfaces", "surfaces"),
            ("motion", "rotations"),
            ("sections", "sections"),
            ("traces", "traces"),
        ):
            if not plan[key]:
                row.setdefault(stage, "unassessed")
            elif row["regeneration"] == "pass" and row.get(stage) not in (
                "pass",
                "fail",
            ):
                raise ValueError(f"Missing {stage} verdict for {name}")
            if (
                plan[key]
                and stage in ("sections", "traces")
                and row["regeneration"] == "pass"
            ):
                data = row.get(stage[:-1] + "_checks", {})
                if set(data) != {item["name"] for item in plan[key]} or (
                    all(d["passed"] for d in data.values()) != (row[stage] == "pass")
                ):
                    raise ValueError(f"Inconsistent {stage} evidence for {name}")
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
    for key in (
        "units",
        "dimensions",
        "probes",
        "interfaces",
        "cases",
        "surfaces",
        "rotations",
        "sections",
        "traces",
    ):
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
