"""Ask whether the earlier nominal STEP parts could satisfy the next order."""

from pathlib import Path

from .compare import load
from .geometry import reopen
from .motion import RotationClearance
from .runner import DETAILS, STAGES, measure
from .sections import Section, SectionRay, SectionTrace
from .study import Dimension, Interface, Probe, RotationFrame, Study
from .surfaces import ProtectedSurface, SurfaceSample


def _contract(plan):
    """Read data only. Neither archive supplies executable Python to this check."""

    def framed(item):
        frame = item["frame"]
        return dict(item, frame=RotationFrame(**frame) if frame else None)

    def section(item):
        data = framed(item)
        for key in ("first", "second"):
            if data[key] is not None:
                data[key] = SectionRay(**data[key])
        return Section(**data)

    def patch(item):
        samples = tuple(
            SurfaceSample(tuple(s["point"]), tuple(s["normal"]))
            for s in item["samples"]
        )
        return ProtectedSurface(**dict(item, samples=samples))

    def no_build(values):
        raise RuntimeError("Archived STEP replay cannot rebuild parts")

    study = Study(
        dimensions={k: Dimension(**v) for k, v in plan["dimensions"].items()},
        cases={k: d for k, d in plan["cases"].items() if k != "nominal"},
        probes=tuple(Probe(**framed(g)) for g in plan["probes"]),
        interfaces=tuple(Interface(**f) for f in plan["interfaces"]),
        surfaces=tuple(map(patch, plan["surfaces"])),
        rotations=tuple(RotationClearance(**r) for r in plan["rotations"]),
        sections=tuple(map(section, plan["sections"])),
        traces=tuple(SectionTrace(**framed(t)) for t in plan["traces"]),
        build=no_build,
    )
    study.validate()
    return study


def replay_nominal(parent, candidate):
    """Measure each nominal export using the same later set of requirements."""
    old, first = load(parent)
    latest, second = load(candidate)
    study = _contract(latest)
    values = {k: d.nominal for k, d in study.dimensions.items()}

    def check(folder, row):
        if row["regeneration"] != "pass" or row["parts"].keys() != study.parts:
            raise ValueError(
                "Replay needs both nominal exports with matching part names"
            )
        bodies = {
            k: reopen(Path(folder) / "nominal" / (k + ".step")) for k in study.parts
        }
        result = measure(study, bodies, {}, values)
        # Report failed names and motion margins without dumping every witness.
        failed = [
            name
            for key in DETAILS
            for name, r in result[key].items()
            if not r["passed"]
        ]
        return dict(
            failed=failed,
            stages={key: result[key] for key in STAGES if key != "regeneration"},
            rotations={
                name: {k: v for k, v in d.items() if k != "samples"}
                for name, d in result["rotation_checks"].items()
            },
            parts={k: p["sha256"] for k, p in row["parts"].items()},
        )

    prior = check(parent, first["nominal"])
    current = check(candidate, second["nominal"])
    return dict(
        order=latest["dimensions"],
        protected_samples_unchanged=old["surfaces"] == latest["surfaces"],
        parent=prior,
        candidate=current,
        candidate_passed=not current["failed"],
        release="hold",
    )
