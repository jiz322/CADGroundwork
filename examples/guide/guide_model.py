"""A roller guard. Installed coordinates are in mm, angles in degrees."""

import math

import build123d as b

from cadwork.construction import ArcSlot


PITCH = 32.0
EARS = (-22.0, 80.0)
HEIGHT = 12.0
ROLLER_RADIUS = 4.0
ROLLER_TOP = 5.0


def _xy(angle, radius=PITCH):
    a = math.radians(angle)
    return radius * math.cos(a), radius * math.sin(a)


def _round_rim(blank, z, radius):
    # Before drilling, each rim consists of two concentric arcs and two end caps.
    rim = blank.edges().filter_by_position(b.Axis.Z, z, z)
    if len(rim) != 4 or any(e.geom_type != b.GeomType.CIRCLE for e in rim):
        raise ValueError(f"Expected four tangent rim arcs at Z = {z}")
    return blank.fillet(radius, rim)


def _blank(shoulder):
    body = ArcSlot(PITCH, 12.0, *EARS).tool(0, HEIGHT)
    if shoulder is not None:
        body = _round_rim(body, HEIGHT, shoulder)
        body = _round_rim(body, 0, 1.25)

    for angle in EARS:
        x, y = _xy(angle)
        through = b.Solid.make_cylinder(2.25, HEIGHT + 2, b.Plane((x, y, -1)))
        recess = b.Solid.make_cylinder(4.25, 5, b.Plane((x, y, HEIGHT - 4)))
        body = body.cut(through, recess)
    return body


def cover(radius=5.0):
    """Reference before cutting the channel. Only the upper shoulder is adjustable."""
    if not 3 <= radius <= 6:
        raise ValueError("Use an upper shoulder radius from 3 to 6 mm")
    return _blank(radius)


def roller():
    return b.Solid.make_cylinder(
        ROLLER_RADIUS, ROLLER_TOP + 2, b.Plane((PITCH, 0, -2))
    )


def _machine(blank, values):
    travel = values["travel"]
    gap = values.get("clearance", 1.5)
    if not (20 <= travel <= 58 and 1.2 <= gap <= 2.0):
        raise ValueError("Travel or clearance outside the guard drawing limits")
    path = ArcSlot(PITCH, ROLLER_RADIUS + gap, 0, travel)
    tool = path.tool(z_min=-1, z_max=ROLLER_TOP + gap)
    return {"cover": blank.cut(tool), "roller": roller()}


def build(values):
    """Machine the working clearance from the underside of the accepted cover."""
    return _machine(cover(), values)


def squared(values):
    """Negative control. Same groove, roller and mounting holes, square rims."""
    return _machine(_blank(None), values)


def shoulder_rays():
    """Fixed inspection stations on both flanks and around the ends of the cover."""
    stations = []
    for angle in (-10, 12, 31, 57, 70):
        stations.extend(((angle, angle), (angle, angle + 180)))
    stations.extend(((-22, -112), (80, 170)))
    rays = []
    for angle, outward in stations:
        cx, cy = _xy(angle)
        for offset in (9.25, 10.4, 11.5):
            dx, dy = _xy(outward, offset)
            x, y = cx + dx, cy + dy
            rays.append(((x, y, 7), (x, y, 13)))
            if offset > 11:
                rays.append(((x, y, -1), (x, y, 2)))
    return tuple(rays)
