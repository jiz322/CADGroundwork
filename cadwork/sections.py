"""Local limits on reopened sections. No implicit choice among multiple walls."""

from dataclasses import dataclass
import math

from .study import Point, RotationFrame, check_names, finite
from .surfaces import _hit, _sensor, _KERNEL_MM


def _length(a, b):
    for point in (a, b):
        if len(point) != 3 or not all(map(finite, point)):
            raise ValueError("Expected three finite coordinates in mm")
    size = math.dist(a, b)
    if not 2 * _KERNEL_MM < size < math.inf:
        raise ValueError("Invalid segment length")
    return size


def _vector(a, b):
    return tuple(y - x for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


@dataclass(frozen=True)
class SectionRay:
    """Depth to one entry, one complete wall, or a free segment."""

    part: str
    start: Point
    end: Point
    kind: str = "depth"

    def validate(self):
        check_names([self.part])
        _length(self.start, self.end)
        if self.kind not in ("depth", "wall", "clear"):
            raise ValueError(f"Unknown section ray kind {self.kind!r}")


@dataclass(frozen=True)
class Section:
    """Bound one length or a signed first-minus-second difference."""

    name: str
    first: SectionRay
    second: SectionRay | None = None
    min_mm: float | None = None
    max_mm: float | None = None
    frame: RotationFrame | None = None

    @property
    def rays(self):
        return (self.first,) if self.second is None else (self.first, self.second)

    def validate(self):
        check_names([self.name])
        for ray in self.rays:
            if not isinstance(ray, SectionRay):
                raise ValueError("Expected a SectionRay")
            ray.validate()
        limits = [v for v in (self.min_mm, self.max_mm) if v is not None]
        if any(r.kind == "clear" for r in self.rays):
            if self.second is not None or limits:
                raise ValueError("Use a single clear ray without bounds")
        elif not limits or not all(map(finite, limits)) or limits != sorted(limits):
            raise ValueError(f"Missing, non-finite or reversed limits for {self.name}")


def _read(ray, body, a, b):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.IntCurveSurface import IntCurveSurface_Tangent
    from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
    from OCP.gp import gp_Pnt, gp_Lin, gp_Dir

    sensor = _sensor(body)
    length = _length(a, b)
    vector = _vector(a, b)
    if ray.kind == "depth":
        point, normal, distance = _hit(sensor, a, vector, 0, length)
        if _dot(normal, vector) >= -1e-6 * length:
            raise ValueError("Expected a transverse entry from outside")
        return dict(value_mm=distance, hits_mm=[point], normal=normal)

    classifier = BRepClass3d_SolidClassifier(body)

    def state(point):
        classifier.Perform(gp_Pnt(*point), _KERNEL_MM)
        return classifier.State()

    if any(state(p) != TopAbs_OUT for p in (a, b)):
        raise ValueError("Place both endpoints in free space")
    line = gp_Lin(gp_Pnt(*a), gp_Dir(*vector))
    sensor.Perform(line, 0, length)
    if not sensor.IsDone():
        raise ValueError("Section intersection failed")
    distances = []
    for i in range(1, sensor.NbPnt() + 1):
        d = sensor.WParameter(i)
        if (
            not _KERNEL_MM < d < length - _KERNEL_MM
            or sensor.State(i) != TopAbs_IN
            or sensor.Transition(i) == IntCurveSurface_Tangent
        ):
            raise ValueError("Ambiguous section crossing")
        distances.append(d)
    distances.sort()
    if ray.kind == "clear":
        if not distances:
            # A coplanar or tangent contact can give no isolated intersections.
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
            from OCP.BRepExtrema import BRepExtrema_DistShapeShape

            edge = BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge()
            gap = BRepExtrema_DistShapeShape(edge, body)
            if not gap.IsDone() or not gap.Value() > _KERNEL_MM:
                raise ValueError("Unresolved or touching clearance segment")
        return dict(
            value_mm=None,
            hits_mm=[sensor.Pnt(i).Coord() for i in range(1, sensor.NbPnt() + 1)],
        )
    if len(distances) != 2:
        raise ValueError(f"Expected one wall, found crossings at {distances} mm")
    lo, hi = distances

    def along(d):
        return tuple(x + d * (v / length) for x, v in zip(a, vector))

    if hi - lo <= 2 * _KERNEL_MM or state(along((lo + hi) / 2)) != TopAbs_IN:
        raise ValueError("Unresolved material interval")
    return dict(value_mm=hi - lo, hits_mm=[along(lo), along(hi)])


def check_section(section, bodies, values=None):
    """Read a validated set of OCCT solids. Unresolved rays fail the declaration."""
    section.validate()
    samples = []
    for ray in section.rays:
        a, b = ray.start, ray.end
        if section.frame is not None:
            a, b = (section.frame.rotate(p, values) for p in (a, b))
        row = dict(part=ray.part, kind=ray.kind, start_mm=a, end_mm=b)
        try:
            row.update(_read(ray, bodies[ray.part], a, b))
        except Exception as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
        samples.append(row)
    result = dict(passed=False, resolved=False, actual_mm=None, samples=samples)
    if any("error" in s for s in samples):
        return result
    result["resolved"] = True
    if section.first.kind == "clear":
        result["passed"] = not samples[0]["hits_mm"]
    else:
        actual = samples[0]["value_mm"]
        if section.second is not None:
            actual -= samples[1]["value_mm"]
        result.update(
            actual_mm=actual,
            passed=(section.min_mm is None or actual >= section.min_mm)
            and (section.max_mm is None or actual <= section.max_mm),
        )
    return result


@dataclass(frozen=True)
class SectionTrace:
    """Sample one side of a profile on three interleaved grids, in mm."""

    name: str
    part: str
    start: Point
    end: Point
    ray: Point
    count: int
    window_mm: float
    max_turn_deg: float
    max_backtrack_mm: float | None = None
    frame: RotationFrame | None = None

    def validate(self):
        check_names([self.name])
        check_names([self.part])
        span = _length(self.start, self.end)
        depth = _length((0, 0, 0), self.ray)
        if abs(_dot(_vector(self.start, self.end), self.ray) / span / depth) > 1e-8:
            raise ValueError("Profile rays must be perpendicular to the station line")
        if (
            type(self.count) is not int
            or self.count < 5
            or not finite(self.window_mm)
            or not 2 * span / self.count
            <= self.window_mm
            <= span * (1 - 1 / self.count)
            or not finite(self.max_turn_deg)
            or self.max_turn_deg <= 0
            or (
                self.max_backtrack_mm is not None
                and (not finite(self.max_backtrack_mm) or self.max_backtrack_mm < 0)
            )
        ):
            raise ValueError(f"Invalid trace limits or resolution for {self.name}")


def _summary(rows, window):
    # Include secants as well as normals. A step between parallel flats
    # would otherwise have zero measured turn on either side.
    peak = back = 0.0
    worst = low = high = peak_start = peak_end = 0
    turn = [0.0]
    for i, row in enumerate(rows):
        if rows[high]["depth_mm"] - row["depth_mm"] > back:
            back = rows[high]["depth_mm"] - row["depth_mm"]
            worst = i
        if row["depth_mm"] > rows[high]["depth_mm"]:
            high = i
        if not i:
            continue
        prev = rows[i - 1]
        chord = math.degrees(
            math.atan2(
                row["depth_mm"] - prev["depth_mm"],
                row["station_mm"] - prev["station_mm"],
            )
        )
        turn.append(
            turn[-1]
            + abs(chord - prev["heading_deg"])
            + abs(row["heading_deg"] - chord)
        )
        while row["station_mm"] - rows[low]["station_mm"] > window + 1e-9:
            low += 1
        if turn[-1] - turn[low] > peak:
            peak = turn[-1] - turn[low]
            peak_start, peak_end = low, i
    return dict(
        turn_deg=peak,
        total_turn_deg=turn[-1],
        net_turn_deg=rows[-1]["heading_deg"] - rows[0]["heading_deg"],
        window_start_mm=rows[peak_start]["station_mm"],
        window_end_mm=rows[peak_end]["station_mm"],
        backtrack_mm=back,
        backtrack_at_mm=rows[worst]["station_mm"],
    )


def check_trace(trace, bodies, values=None):
    """Bound sampled turn over station distance and optional depth decrease."""
    trace.validate()
    a, b, ray = trace.start, trace.end, trace.ray
    if trace.frame is not None:
        a, b = (trace.frame.rotate(p, values) for p in (a, b))
        ray = _vector(
            trace.frame.rotate((0, 0, 0), values), trace.frame.rotate(ray, values)
        )
    sensor = _sensor(bodies[trace.part])
    span, depth = _length(a, b), _length((0, 0, 0), ray)
    axis = tuple(v / span for v in _vector(a, b))
    direction = tuple(v / depth for v in ray)

    def summarize(phase, rows, expected):
        grid = dict(phase=phase, measured=len(rows), passed=False)
        if len(rows) == expected:
            grid.update(_summary(rows, trace.window_mm))
            grid["passed"] = grid["turn_deg"] <= trace.max_turn_deg and (
                trace.max_backtrack_mm is None
                or grid["backtrack_mm"] <= trace.max_backtrack_mm + 1e-10
            )
        return grid

    samples, grids = [], []
    for phase in (0.25, 0.5, 0.75):
        rows = []
        for i in range(trace.count):
            offset = (i + phase) * span / trace.count
            origin = tuple(x + offset * v for x, v in zip(a, axis))
            row = dict(phase=phase, station_mm=offset, origin_mm=origin)
            try:
                point, normal, distance = _hit(sensor, origin, ray, 0, depth)
                across = _dot(normal, direction)
                if across >= -1e-6:
                    raise ValueError("Expected a transverse profile entry from outside")
                slope = -_dot(normal, axis) / across
                row.update(
                    point_mm=point,
                    heading_deg=math.degrees(math.atan(slope)),
                    depth_mm=distance,
                )
                rows.append(row)
            except Exception as exc:
                row["error"] = f"{type(exc).__name__}: {exc}"
            samples.append(row)
        grids.append(summarize(phase, rows, trace.count))
    # Periodic ridges can give a different constant depth on each grid.
    # Require the interleaved comparison as well as each individual grid.
    ordered = sorted(
        (r for r in samples if "error" not in r), key=lambda r: r["station_mm"]
    )
    grids.append(summarize("combined", ordered, 3 * trace.count))
    return dict(
        passed=all(g["passed"] for g in grids),
        unresolved=sum("error" in r for r in samples),
        grids=grids,
        samples=samples,
    )
