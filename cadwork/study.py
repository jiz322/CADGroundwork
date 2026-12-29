"""Define intent independently of builder code. Coordinates and edits are in mm."""

from dataclasses import dataclass, field
from itertools import product
import math
import re
from typing import Callable

Point = tuple[float, float, float]


@dataclass(frozen=True)
class Dimension:
    nominal: float
    max_delta: float


@dataclass(frozen=True)
class Probe:
    name: str
    part: str
    start: Point
    end: Point
    distance: float
    motion: dict[str, float] = field(default_factory=dict)
    tolerance: float = 0.00002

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

    @property
    def parts(self):
        return {g.part for g in self.probes} | {
            p for fit in self.interfaces for p in (fit.first, fit.second)
        }

    def validate(self):
        if not self.cases or not self.dimensions or not callable(self.build):
            raise ValueError("Provide dimensions, edits and a builder")
        check_names(self.dimensions)
        check_names(["nominal", *self.cases])
        check_names(self.parts)
        check_names(g.name for g in (*self.probes, *self.interfaces))
        for k, d in self.dimensions.items():
            if not finite(d.nominal) or not finite(d.max_delta) or d.max_delta <= 0:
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
                ):
                    raise ValueError(f"Unknown, zero or excessive shift in {case}: {k}")
                tested.add(k)
        covered = set()
        for g in (*self.probes, *self.interfaces):
            if any(len(p) != 3 or not all(map(finite, p)) for p in (g.start, g.end)):
                raise ValueError(f"Bad endpoints for {g.name}")
            length = math.dist(g.start, g.end)
            if not finite(g.tolerance) or not 0 < g.tolerance < length / 2:
                raise ValueError(f"Bad tolerance or segment length for {g.name}")
            if isinstance(g, Probe):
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
            or not any(not g.motion for g in self.probes)
        ):
            raise ValueError(
                "Exercise and measure every dimension and include a fixed datum"
            )
