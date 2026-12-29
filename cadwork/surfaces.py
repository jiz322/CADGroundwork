"""Register fixed surface witnesses and replay them on installed STEP solids.

Each measurement concerns one local crossing of the original outward normal.
The finite samples constrain neither the entire face nor its curvature.
"""

from dataclasses import dataclass
import math

Point = tuple[float, float, float]
_KERNEL_MM = 1e-7


@dataclass(frozen=True)
class SurfaceSample:
    """A point in mm and an outward unit normal in the installation frame."""

    point: Point
    normal: Point


@dataclass(frozen=True)
class ProtectedSurface:
    """Samples from an independent reference, shared across every edit."""

    name: str
    part: str
    samples: tuple[SurfaceSample, ...]
    tolerance_mm: float = 0.01
    tolerance_deg: float = 0.1

    def validate(self):
        from .study import check_names, finite

        check_names([self.name])
        check_names([self.part])
        if (
            not finite(self.tolerance_mm)
            or self.tolerance_mm <= 0
            or not math.isfinite(2 * self.tolerance_mm)
            or not finite(self.tolerance_deg)
            or not 0 < self.tolerance_deg < 180
        ):
            raise ValueError(f"Invalid surface tolerances for {self.name}")
        if not isinstance(self.samples, tuple) or not self.samples:
            raise ValueError(f"Supply a nonempty tuple of samples for {self.name}")
        for i, sample in enumerate(self.samples):
            if (
                not isinstance(sample, SurfaceSample)
                or any(
                    not isinstance(p, tuple) or len(p) != 3 or not all(map(finite, p))
                    for p in (sample.point, sample.normal)
                )
                or not math.isclose(math.hypot(*sample.normal), 1.0, rel_tol=1e-9)
            ):
                raise ValueError(f"Invalid point or unit normal for {self.name}[{i}]")

    @classmethod
    def capture(cls, name, part, reference, rays, **kwargs):
        """Sample a build123d reference with ordered (start, end) segments.

        Each ray must pierce exactly one face away from its trim and seams.
        Its direction need not match the outward normal used for verification.
        """
        from .geometry import validate

        validate(reference.wrapped)
        sensor = _sensor(reference.wrapped)
        samples = []
        for i, (start, end) in enumerate(rays):
            a, b = tuple(start), tuple(end)
            if len(a) != 3 or len(b) != 3 or not all(map(math.isfinite, a + b)):
                raise ValueError(f"Invalid segment for {name}[{i}]")
            length = math.dist(a, b)
            if not math.isfinite(length) or length <= 2 * _KERNEL_MM:
                raise ValueError(f"Invalid segment length for {name}[{i}]")
            direction = tuple(y - x for x, y in zip(a, b))
            try:
                point, normal, _ = _hit(sensor, a, direction, 0.0, length)
            except ValueError as exc:
                raise ValueError(f"{name}[{i}] {exc}") from exc
            samples.append(SurfaceSample(point, normal))
        surface = cls(name, part, tuple(samples), **kwargs)
        surface.validate()
        return surface


def _sensor(body):
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

    sensor = IntCurvesFace_ShapeIntersector()
    sensor.Load(body, _KERNEL_MM)
    return sensor


def _hit(sensor, point, direction, lo, hi):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.IntCurveSurface import IntCurveSurface_Tangent
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from .edges import direction as orientation

    line = gp_Lin(gp_Pnt(*point), gp_Dir(*direction))
    sensor.Perform(line, lo, hi)
    if not sensor.IsDone():
        raise ValueError("Surface intersection failed")
    if sensor.NbPnt() != 1:
        raise ValueError(f"Expected one surface crossing, found {sensor.NbPnt()}")
    distance = sensor.WParameter(1)
    if (
        not lo + _KERNEL_MM < distance < hi - _KERNEL_MM
        or sensor.State(1) != TopAbs_IN
        or sensor.Transition(1) == IntCurveSurface_Tangent
    ):
        raise ValueError("Expected a transverse crossing inside one trimmed face")
    face = sensor.Face(1)
    props = BRepLProp_SLProps(
        BRepAdaptor_Surface(face), sensor.UParameter(1), sensor.VParameter(1), 1, 1e-9
    )
    if not props.IsNormalDefined():
        raise ValueError("Undefined surface normal")
    sign = orientation(face)
    normal = tuple(sign * x for x in props.Normal().Coord())
    hit = sensor.Pnt(1).Coord()
    if not all(map(math.isfinite, hit + normal)):
        raise ValueError("Non-finite surface observation")
    return hit, normal, distance


def check_surface(surface, bodies):
    """Measure sampled displacement and normal change on an OCCT readback.

    Search half-width is the larger of 0.05 mm and twice the position tolerance.
    Positive displacement is outward. An unmeasurable sample fails the patch.
    Maxima include only measured samples and are null if none could be measured.
    The worst witness is the first unresolved sample, otherwise the largest
    fraction of either limit.
    """
    from OCP.gp import gp_Dir

    surface.validate()
    sensor = _sensor(bodies[surface.part])
    reach = max(0.05, 2 * surface.tolerance_mm)
    rows = []
    for i, sample in enumerate(surface.samples):
        row = dict(
            index=i,
            point=sample.point,
            normal=sample.normal,
            observed_point=None,
            observed_normal=None,
            signed_mm=None,
            error_mm=None,
            angle_deg=None,
            passed=False,
        )
        try:
            point, normal, signed = _hit(
                sensor, sample.point, sample.normal, -reach, reach
            )
            angle = math.degrees(gp_Dir(*sample.normal).Angle(gp_Dir(*normal)))
            if not math.isfinite(angle):
                raise ValueError("Non-finite normal change")
            row.update(
                observed_point=point,
                observed_normal=normal,
                signed_mm=signed,
                error_mm=abs(signed),
                angle_deg=angle,
                passed=abs(signed) <= surface.tolerance_mm
                and angle <= surface.tolerance_deg,
            )
        except Exception as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
        rows.append(row)

    def severity(row):
        if "error" in row:
            return math.inf
        return max(
            row["error_mm"] / surface.tolerance_mm,
            row["angle_deg"] / surface.tolerance_deg,
        )

    measured = [r for r in rows if "error" not in r]
    return dict(
        passed=all(r["passed"] for r in rows),
        sample_count=len(rows),
        measured_count=len(measured),
        max_error_mm=max((r["error_mm"] for r in measured), default=None),
        max_angle_deg=max((r["angle_deg"] for r in measured), default=None),
        worst=max(rows, key=severity),
        samples=rows,
    )
