"""Editable geometric primitives. Import the modelling kernel only when building."""

from dataclasses import dataclass
import math

from .study import Point, finite


@dataclass(frozen=True)
class ConicBlend:
    """Rational quadratic with fixed ends and tangents through a virtual corner.

    At curve parameter 1/2, rho is the fraction of the distance from the
    chord midpoint to the corner. The construction guarantees tangency only.
    """

    start: Point
    corner: Point
    end: Point
    rho: float

    def __post_init__(self):
        if not finite(self.rho) or not 0 < self.rho < 1:
            raise ValueError("Choose a conic fraction strictly between 0 and 1")
        for point in (self.start, self.corner, self.end):
            if len(point) != 3 or not all(map(finite, point)):
                raise ValueError("Expected finite 3D control points")
        u, v = (
            tuple(a - b for a, b in zip(p, self.corner)) for p in (self.start, self.end)
        )
        cross = (
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        )
        if not math.hypot(*cross) > 1e-10 * math.hypot(*u) * math.hypot(*v):
            raise ValueError("A blend needs distinct, non-collinear points")

    def edge(self):
        import build123d as b

        return b.Edge.make_bezier(
            self.start,
            self.corner,
            self.end,
            weights=[1, self.rho / (1 - self.rho), 1],
        )


@dataclass(frozen=True)
class ArcSlot:
    """Round-ended XY slot about the origin. Angles are measured from +X toward +Y.

    The section traces a disc of radius half_width along the indicated centreline.
    The caller decides the part, pose, machining depth and clearance allowance.
    """

    radius: float
    half_width: float
    start_deg: float
    end_deg: float

    def __post_init__(self):
        if not all(
            map(finite, (self.radius, self.half_width, self.start_deg, self.end_deg))
        ):
            raise ValueError("Expected finite slot dimensions and angles")
        if not 0 < self.half_width < self.radius:
            raise ValueError("Slot half-width must be positive and below the radius")
        if not 0 < abs(self.end_deg - self.start_deg) <= 180:
            raise ValueError("Choose a nonzero sweep of at most 180 degrees")

    def tool(self, z_min, z_max):
        """Return a solid cutter, including both round caps, between two Z planes."""
        if not finite(z_min) or not finite(z_max) or z_min >= z_max:
            raise ValueError("Expected increasing Z limits")
        import build123d as b

        lo, hi = sorted(map(math.radians, (self.start_deg, self.end_deg)))
        mid = (lo + hi) / 2
        outer = self.radius + self.half_width
        inner = self.radius - self.half_width

        def polar(angle, radius, tangent=0.0):
            c, s = math.cos(angle), math.sin(angle)
            return (radius * c - tangent * s, radius * s + tangent * c, z_min)

        arc = b.Edge.make_three_point_arc
        boundary = b.Wire(
            [
                arc(polar(lo, outer), polar(mid, outer), polar(hi, outer)),
                arc(
                    polar(hi, outer),
                    polar(hi, self.radius, self.half_width),
                    polar(hi, inner),
                ),
                arc(polar(hi, inner), polar(mid, inner), polar(lo, inner)),
                arc(
                    polar(lo, inner),
                    polar(lo, self.radius, -self.half_width),
                    polar(lo, outer),
                ),
            ]
        )
        return b.Solid.extrude(b.Face(boundary), (0, 0, z_max - z_min))
