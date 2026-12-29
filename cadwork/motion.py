"""Verify a rigid rotation of one STEP occurrence about a fixed world axis."""

from collections import deque
from dataclasses import dataclass
from itertools import product
import math

from .study import Point, check_names, finite

_MAX_SAMPLES = 4097
_DEFLECTION_MM = 1e-7


@dataclass(frozen=True)
class RotationClearance:
    """Rotate from start_deg to the absolute end angle given by travel.

    The as-built moving solid is at zero degrees. The positive direction
    follows the right-hand rule about the axis through center.
    """

    name: str
    moving: str
    fixed: str
    center: Point
    axis: Point
    travel: str
    min_gap_mm: float
    start_deg: float = 0.0
    max_step_deg: float = 5.0

    def validate(self):
        check_names((self.name,))
        check_names((self.moving, self.fixed))
        check_names((self.travel,))
        for point in (self.center, self.axis):
            if len(point) != 3 or not all(map(finite, point)):
                raise ValueError(f"Invalid rotation frame for {self.name}")
        if not 0 < math.hypot(*self.axis) < math.inf:
            raise ValueError(f"Invalid rotation axis for {self.name}")
        if (
            not finite(self.start_deg)
            or not finite(self.max_step_deg)
            or not 0 < self.max_step_deg <= 180
            or not finite(self.min_gap_mm)
            or self.min_gap_mm <= 0
        ):
            raise ValueError(
                f"Invalid rotation step, start or clearance for {self.name}"
            )


def _solid(shape):
    # OCCT can return a positive boundary gap for nested solids if either
    # occurrence retains a compound wrapper. Query the installed solid itself.
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer

    it = TopExp_Explorer(shape, TopAbs_SOLID)
    if not it.More():
        raise ValueError("Expected a solid for the rotation check")
    solid = it.Current()
    it.Next()
    if it.More():
        raise ValueError("Expected a single solid for the rotation check")
    return solid


def _radius_bound(shape, axis):
    """Distance to a line is convex, so the box corners bound every radius."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.gp import gp_Lin, gp_Pnt

    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, True)
    if box.IsVoid() or box.IsOpen():
        raise ValueError("Expected a bounded moving solid")
    line = gp_Lin(axis)
    corners = product(*zip(box.CornerMin().Coord(), box.CornerMax().Coord()))
    radius = max(line.Distance(gp_Pnt(*corner)) for corner in corners)
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("Invalid moving radius")
    return radius


def check_rotation(check, bodies, values):
    """Bound the clearance between samples and fail if it remains unresolved.

    At every pose, the nearest sampled endpoint is at most half an interval
    away. A point at radius R moves by at most 2R sin(interval / 4) over that
    angle. Subtract this chord bound and the numerical guard from the smaller
    endpoint gap, bisecting intervals whose lower bound is insufficient.
    """
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    from OCP.TopLoc import TopLoc_Location

    from .geometry import max_tolerance

    check.validate()
    start, end = check.start_deg, values[check.travel]
    if not finite(end) or not finite(end - start):
        raise ValueError(f"Invalid travel for {check.name}")
    moving, fixed = (_solid(bodies[key]) for key in (check.moving, check.fixed))
    norm = math.hypot(*check.axis)
    axis = gp_Ax1(gp_Pnt(*check.center), gp_Dir(*(v / norm for v in check.axis)))
    radius = _radius_bound(moving, axis)
    guard = max_tolerance(moving) + max_tolerance(fixed) + _DEFLECTION_MM
    gaps = {}

    def measure(angle):
        trsf = gp_Trsf()
        trsf.SetRotation(axis, math.radians(math.remainder(angle, 360.0)))
        placed = moving.Moved(TopLoc_Location(trsf))
        query = BRepExtrema_DistShapeShape(placed, fixed, _DEFLECTION_MM)
        if not query.IsDone() or not query.NbSolution():
            raise ValueError(f"Distance failed at {angle} degrees")
        gap = 0.0 if query.InnerSolution() else query.Value()
        if not math.isfinite(gap) or gap < 0:
            raise ValueError(f"Unreliable distance at {angle} degrees")
        gaps[angle] = gap
        return gap

    def result(status, error=None, bound=None):
        worst = min(gaps, key=gaps.get)
        row = dict(
            passed=status == "clear",
            status=status,
            min_gap_mm=gaps[worst],
            worst_deg=worst,
            radius_bound_mm=radius,
            numerical_guard_mm=guard,
            lower_bound_mm=bound,
            sample_count=len(gaps),
            samples=[
                dict(angle_deg=a, gap_mm=gaps[a])
                for a in sorted(gaps, reverse=end < start)
            ],
        )
        if error:
            row["error"] = error
        return row

    def failure():
        if min(gaps.values()) <= _DEFLECTION_MM:
            return result("interference", "Contact, overlap or sub-resolution gap")
        if min(gaps.values()) < check.min_gap_mm:
            return result("insufficient_clearance", "Measured gap below the limit")
        return result("unresolved", "Measured margin is within the numerical guard")

    measure(start)
    if start != end:
        measure(end)
    if min(gaps.values()) - guard < check.min_gap_mm:
        return failure()
    if start == end:
        return result("clear", bound=gaps[start] - guard)

    # Uniform coarse grid, then split only intervals that need more evidence.
    steps = abs(end - start) / check.max_step_deg
    exhausted = f"Could not bound the sweep within {_MAX_SAMPLES} samples"
    if steps > _MAX_SAMPLES - 1:
        return result("unresolved", exhausted)
    count = max(1, math.ceil(steps))
    angles = [start]
    for i in range(1, count):
        angle = start + (end - start) * (i / count)
        if angle in gaps:
            return result("unresolved", "Cannot resolve the requested angular step")
        if measure(angle) - guard < check.min_gap_mm:
            return failure()
        angles.append(angle)
    angles.append(end)
    intervals = deque(zip(angles, angles[1:]))
    lower = math.inf
    while intervals:
        a, b = intervals.popleft()
        chord = 2 * radius * math.sin(math.radians(abs(b - a)) / 4)
        bound = min(gaps[a], gaps[b]) - guard - chord
        if bound >= check.min_gap_mm:
            lower = min(lower, bound)
            continue
        mid = a + (b - a) / 2
        if len(gaps) >= _MAX_SAMPLES or mid in gaps:
            return result("unresolved", exhausted)
        if measure(mid) - guard < check.min_gap_mm:
            return failure()
        intervals.extend(((a, mid), (mid, b)))
    return result("clear", bound=lower)
