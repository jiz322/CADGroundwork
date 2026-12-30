"""Run a trusted Python study with a fresh evidence directory per invocation."""

from dataclasses import asdict
from pathlib import Path
from types import MappingProxyType
import json
import platform
import sys
import time
import runpy
import traceback

import build123d as b
import OCP
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt

from .geometry import crossing, digest, overlap, reopen, validate, volume, max_tolerance
from .motion import check_rotation
from .sections import check_section, check_trace
from .surfaces import check_surface


STAGES = (
    "regeneration",
    "dimensions",
    "fit",
    "surfaces",
    "motion",
    "sections",
    "traces",
)
DETAILS = (
    "measurements",
    "interfaces",
    "surface_checks",
    "rotation_checks",
    "section_checks",
    "trace_checks",
)


def write(path, data):
    with path.open("x", encoding="utf8") as file:
        json.dump(data, file, indent=2, allow_nan=False)
        file.write("\n")


def check_probe(probe, bodies, delta, values):
    expected = probe.expected(delta)
    segment = probe.placed(values)
    measured = crossing(bodies[probe.part], segment)
    return dict(
        start_mm=segment.start,
        end_mm=segment.end,
        expected_mm=expected,
        actual_mm=measured,
        error_mm=measured - expected,
        passed=abs(expected - measured) <= probe.tolerance,
    )


def check_fit(fit, bodies):
    a, b = bodies[fit.first], bodies[fit.second]
    common = overlap(a, b)
    result = dict(overlap_mm3=common, passed=False)
    for body, inside, outside in ((a, fit.start, fit.end), (b, fit.end, fit.start)):
        for point, expected in ((inside, TopAbs_IN), (outside, TopAbs_OUT)):
            if (
                BRepClass3d_SolidClassifier(body, gp_Pnt(*point), 1e-7).State()
                != expected
            ):
                return dict(
                    result, error="Segment endpoints do not bracket the facing surfaces"
                )
    gap = crossing(b, fit) - crossing(a, fit)
    supported = fit.max_gap is None or gap <= fit.max_gap + fit.tolerance
    return dict(
        result,
        gap_mm=gap,
        passed=common <= fit.max_overlap_mm3
        and gap >= fit.min_gap - fit.tolerance
        and supported,
    )


def evaluate(checks, measure):
    details = {}
    for check in checks:
        try:
            details[check.name] = measure(check)
        except Exception as exc:
            details[check.name] = dict(
                passed=False, error=f"{type(exc).__name__}: {exc}"
            )
    if not details:
        return "unassessed", details
    return ("pass" if all(x["passed"] for x in details.values()) else "fail"), details


def trial(study, name, delta, out):
    out.mkdir()
    values = {k: d.nominal + delta.get(k, 0) for k, d in study.dimensions.items()}
    row = dict(
        case=name,
        regeneration="fail",
        dimensions="unassessed",
        fit="unassessed",
        surfaces="unassessed",
        motion="unassessed",
        sections="unassessed",
        traces="unassessed",
        release="hold",
        parts={},
    )
    if any(d.unit != "mm" for d in study.dimensions.values()):
        row.update(
            delta=delta,
            values=values,
            units={k: d.unit for k, d in study.dimensions.items()},
        )
    else:
        row.update(delta_mm=delta, values_mm=values)
    stage = "build"
    try:
        models = study.build(MappingProxyType(values))
        if set(models) != study.parts:
            raise ValueError(
                f"Unexpected or missing occurrences: {set(models)^study.parts}"
            )
        bodies = {}
        for key in sorted(study.parts):
            stage = "native " + key
            model = models[key]
            validate(model.wrapped)
            path = out / (key + ".step")
            stage = "export " + key
            if not b.export_step(model, str(path)):
                raise ValueError("STEP writer failed")
            stage = "readback " + key
            bodies[key] = reopen(path)
            row["parts"][key] = dict(
                sha256=digest(path),
                native_mm3=volume(model.wrapped),
                step_mm3=volume(bodies[key]),
                native_tolerance_mm=max_tolerance(model.wrapped),
                step_tolerance_mm=max_tolerance(bodies[key]),
            )
        row["regeneration"] = "pass"
    except Exception as exc:
        row.update(stage=stage, error=f"{type(exc).__name__}: {exc}")
        (out / "failure.txt").write_text(traceback.format_exc(), encoding="utf8")
        return row
    row.update(measure(study, bodies, delta, values))
    return row


def measure(study, bodies, delta, values):
    """Run the same checks on a new build or on the previous STEP geometry."""
    row = {}
    row["dimensions"], row["measurements"] = evaluate(
        study.probes, lambda g: check_probe(g, bodies, delta, values)
    )
    row["fit"], row["interfaces"] = evaluate(
        study.interfaces, lambda g: check_fit(g, bodies)
    )
    row["surfaces"], row["surface_checks"] = evaluate(
        study.surfaces, lambda s: check_surface(s, bodies)
    )
    row["motion"], row["rotation_checks"] = evaluate(
        study.rotations, lambda r: check_rotation(r, bodies, values)
    )
    row["sections"], row["section_checks"] = evaluate(
        study.sections, lambda s: check_section(s, bodies, values)
    )
    row["traces"], row["trace_checks"] = evaluate(
        study.traces, lambda t: check_trace(t, bodies, values)
    )
    return row


def run(file, out):
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    file, out = Path(file).resolve(), Path(out).resolve()
    if out.exists():
        raise FileExistsError(f"Choose a fresh output folder: {out}")
    original = sys.path.copy()
    loaded = set(sys.modules)
    try:
        sys.path.insert(0, str(file.parent))
        study = runpy.run_path(str(file))["study"]
        return execute(study, file, out)
    finally:
        sys.path[:] = original
        # A later study in a different directory may also import "model".
        # Avoid measuring stale code while fingerprinting the new source.
        for name in set(sys.modules) - loaded:
            source = getattr(sys.modules.get(name), "__file__", None)
            if source and Path(source).resolve().is_relative_to(file.parent):
                sys.modules.pop(name, None)


def execute(study, file, out):
    study.validate()

    def fingerprints():
        return {p: digest(file.parent / p) for p in [file.name, *study.inputs]}

    def engine():
        return {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))}

    evidence = dict(
        python=platform.python_version(),
        build123d=b.__version__,
        ocp=OCP.__version__,
        files=fingerprints(),
        engine=engine(),
        units=(
            "mm"
            if all(d.unit == "mm" for d in study.dimensions.values())
            else "per_dimension"
        ),
        dimensions={k: asdict(d) for k, d in study.dimensions.items()},
        probes=list(map(asdict, study.probes)),
        interfaces=list(map(asdict, study.interfaces)),
        surfaces=list(map(asdict, study.surfaces)),
        rotations=list(map(asdict, study.rotations)),
        sections=list(map(asdict, study.sections)),
        traces=list(map(asdict, study.traces)),
        cases={"nominal": {}, **study.cases},
    )
    out.mkdir(parents=True)
    write(out / "plan.json", evidence)
    results = []
    for name, delta in evidence["cases"].items():
        start = time.monotonic()
        row = trial(study, name, delta, out / name)
        row["seconds"] = round(time.monotonic() - start, 3)
        results.append(row)
        write(out / name / "result.json", row)
        print(
            name,
            *(f"{k}={row[k]}" for k in (*STAGES, "release")),
            flush=True,
        )
        if "error" in row:
            print(" ", row["stage"], row["error"])
        for k in DETAILS:
            for item, data in row.get(k, {}).items():
                if not data["passed"]:
                    print(
                        " ",
                        item,
                        {
                            field: value
                            for field, value in data.items()
                            if field != "samples"
                        },
                    )
    stable = evidence["files"] == fingerprints() and evidence["engine"] == engine()
    passed = stable and all(
        r["regeneration"] == r["dimensions"] == "pass"
        and all(r[stage] != "fail" for stage in STAGES)
        for r in results
    )
    write(
        out / "report.json",
        dict(
            plan_sha256=digest(out / "plan.json"),
            inputs_unchanged=stable,
            declared_checks_passed=passed,
            release="hold",
            results=results,
        ),
    )
    return passed
