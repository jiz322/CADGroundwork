"""Independent geometric requirements. Coordinates in mm, angular inputs in degrees."""

from dataclasses import dataclass, field, replace
from itertools import product
import math
import re
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from .motion import RotationClearance
    from .sections import Section, SectionTrace
    from .surfaces import ProtectedSurface

Point = tuple[float, float, float]


@dataclass(frozen=True)
class Dimension:
    nominal: float
    max_delta: float
    unit: str = "mm"


@dataclass(frozen=True)
class RotationFrame:
    """Place a measurement segment at the absolute angle of a named control."""

    angle: str
    center: Point = (0, 0, 0)
    axis: Point = (0, 0, 1)

    def validate(self, dimensions):
        if self.angle not in dimensions or dimensions[self.angle].unit != "deg":
            raise ValueError(f"Expected a degree control for {self.angle}")
        if any(
            len(p) != 3 or not all(map(finite, p)) for p in (self.center, self.axis)
        ):
            raise ValueError("Invalid rotation frame")
        if not 0 < math.hypot(*self.axis) < math.inf:
            raise ValueError("Expected a finite nonzero axis")

    def rotate(self, point, values):
        # Rodrigues' formula in the installed coordinate system.
        offset = tuple(p - c for p, c in zip(point, self.center))
        direction = tuple(a / math.hypot(*self.axis) for a in self.axis)
        dot = sum(a * p for a, p in zip(direction, offset))
        x, y, z = direction
        u, v, w = offset
        cross = (y * w - z * v, z * u - x * w, x * v - y * u)
        theta = math.radians(values[self.angle])
        co, si = math.cos(theta), math.sin(theta)
        return tuple(
            c + p * co + k * si + a * dot * (1 - co)
            for c, p, k, a in zip(self.center, offset, cross, direction)
        )


@dataclass(frozen=True)
class Probe:
    name: str
    part: str
    start: Point
    end: Point
    distance: float
    motion: dict[str, float] = field(default_factory=dict)
    tolerance: float = 0.00002
    frame: RotationFrame | None = None

    def placed(self, values):
        if self.frame is None:
            return self
        return replace(
            self,
            start=self.frame.rotate(self.start, values),
            end=self.frame.rotate(self.end, values),
            frame=None,
        )

    def expected(self, delta):
        return self.distance + sum(
            gain * delta.get(k, 0) for k, gain in self.motion.items()
        )


@dataclass(frozen=True)
class Interface:
    """Point the segment out of the first solid and into its neighbour."""

    name: str
    first: str
    second: str
    start: Point
    end: Point
    min_gap: float = 0
    max_gap: float | None = None
    tolerance: float = 0.00002
    max_overlap_mm3: float = 1e-8


def symmetric_cases(steps, pairs=()):
    """Return both signs per dimension and the four corners of each named pair."""
    cases = {}
    for keys in [*((k,) for k in steps), *pairs]:
        if len(set(keys)) != len(keys) or len(keys) not in (1, 2):
            raise ValueError(f"Expected one or two distinct names, got {keys}")
        for signs in product((-1, 1), repeat=len(keys)):
            name = "_".join(
                k + ("_up" if s > 0 else "_down") for k, s in zip(keys, signs)
            )
            if name in cases or any(
                not finite(steps[k]) or steps[k] <= 0 for k in keys
            ):
                raise ValueError(f"Duplicate case or invalid step for {keys}")
            cases[name] = {k: s * steps[k] for k, s in zip(keys, signs)}
    return cases


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def check_names(names):
    seen = set()
    for name in names:
        if (
            not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_-]*", name)
            or name.lower() in seen
        ):
            raise ValueError(f"Invalid or duplicate identifier {name!r}")
        seen.add(name.lower())


@dataclass(frozen=True)
class Study:
    dimensions: dict[str, Dimension]
    cases: dict[str, dict[str, float]]
    probes: tuple[Probe, ...]
    interfaces: tuple[Interface, ...]
    build: Callable
    inputs: tuple[str, ...] = ()
    surfaces: tuple["ProtectedSurface", ...] = ()
    rotations: tuple["RotationClearance", ...] = ()
    sections: tuple["Section", ...] = ()
    traces: tuple["SectionTrace", ...] = ()

    @property
    def parts(self):
        return (
            {g.part for g in (*self.probes, *self.surfaces, *self.traces)}
            | {ray.part for s in self.sections for ray in s.rays}
            | {p for fit in self.interfaces for p in (fit.first, fit.second)}
            | {p for r in self.rotations for p in (r.moving, r.fixed)}
        )

    def validate(self):
        if not self.cases or not self.dimensions or not callable(self.build):
            raise ValueError("Provide dimensions, edits and a builder")
        check_names(self.dimensions)
        check_names(["nominal", *self.cases])
        check_names(self.parts)
        check_names(
            g.name
            for g in (
                *self.probes,
                *self.interfaces,
                *self.surfaces,
                *self.rotations,
                *self.sections,
                *self.traces,
            )
        )
        for k, d in self.dimensions.items():
            if (
                not finite(d.nominal)
                or not finite(d.max_delta)
                or d.max_delta <= 0
                or d.unit not in ("mm", "deg")
            ):
                raise ValueError(f"Invalid limits for {k}")
        tested = set()
        for case, changes in self.cases.items():
            if not changes:
                raise ValueError(f"Empty edit {case}")
            for k, dx in changes.items():
                if (
                    k not in self.dimensions
                    or not finite(dx)
                    or not 0 < abs(dx) <= self.dimensions[k].max_delta
                    or not finite(self.dimensions[k].nominal + dx)
                ):
                    raise ValueError(f"Unknown, zero or excessive shift in {case}: {k}")
                tested.add(k)
        for surface in self.surfaces:
            surface.validate()
        for check in (*self.sections, *self.traces):
            check.validate()
            if check.frame is not None:
                check.frame.validate(self.dimensions)
        for rotation in self.rotations:
            rotation.validate()
            d = self.dimensions.get(rotation.travel)
            if d is None or d.unit != "deg":
                raise ValueError(f"Expected a degree control for {rotation.name}")
        covered = set()
        for g in (*self.probes, *self.interfaces):
            if any(len(p) != 3 or not all(map(finite, p)) for p in (g.start, g.end)):
                raise ValueError(f"Bad endpoints for {g.name}")
            length = math.dist(g.start, g.end)
            if not finite(g.tolerance) or not 0 < g.tolerance < length / 2:
                raise ValueError(f"Bad tolerance or segment length for {g.name}")
            if isinstance(g, Probe):
                if g.frame is not None:
                    g.frame.validate(self.dimensions)
                    covered.add(g.frame.angle)
                for k, v in g.motion.items():
                    if k not in self.dimensions or not finite(v) or not v:
                        raise ValueError(f"Invalid motion for {g.name}")
                    covered.add(k)
                if not finite(g.distance) or any(
                    not g.tolerance < g.expected(change) < length - g.tolerance
                    for change in [{}, *self.cases.values()]
                ):
                    raise ValueError(f"Target outside segment for {g.name}")
            elif (
                g.first == g.second
                or not finite(g.min_gap)
                or g.min_gap < 0
                or (
                    g.max_gap is not None
                    and (not finite(g.max_gap) or g.max_gap < g.min_gap)
                )
                or not finite(g.max_overlap_mm3)
                or g.max_overlap_mm3 < 0
            ):
                raise ValueError(f"Invalid fit limits for {g.name}")
        if (
            covered != self.dimensions.keys()
            or covered != tested
            or not any(not g.motion and g.frame is None for g in self.probes)
        ):
            raise ValueError(
                "Exercise and measure every dimension and include a fixed datum"
            )
