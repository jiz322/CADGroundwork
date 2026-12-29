"""Requirements measured independently of the cutter that makes the groove."""

import json
import math
from pathlib import Path

from cadwork import (
    Dimension,
    Interface,
    Probe,
    ProtectedSurface,
    RotationClearance,
    RotationFrame,
    Study,
    SurfaceSample,
    symmetric_cases,
)
from guide_model import build


def shoulders():
    # Keep the approved positions and normals independent of the current builder.
    rows = json.loads(Path(__file__).with_name("shoulders.json").read_bytes())
    samples = tuple(SurfaceSample(tuple(p), tuple(n)) for p, n in rows)
    return ProtectedSurface("shoulders", "cover", samples, 0.01, 0.1)


def mounting_holes():
    """Opposed witnesses verify both hole centres and both counterbore seats."""
    for end, angle in (("low", -22), ("high", 80)):
        x = 32 * math.cos(math.radians(angle))
        y = 32 * math.sin(math.radians(angle))
        for side, (dx, dy) in enumerate(
            ((0.6, 0.8), (-0.8, 0.6), (-0.6, -0.8), (0.8, -0.6))
        ):
            for feature, z, radius in (("bolt", 4, 2.25), ("recess", 10, 4.25)):
                yield Probe(
                    f"{feature}_{end}_{side}",
                    "cover",
                    (x, y, z),
                    (x + 5 * dx, y + 5 * dy, z),
                    radius,
                )
        yield Probe(f"seat_{end}", "cover", (x + 3, y, 7), (x + 3, y, 9), 1)


def order(
    *, builder=build, travel=32, clearance=1.5, travel_step=10, clearance_step=0.25
):
    """Give both dimensions a response test, including four combined edits."""
    # This radial section stays within every channel, including the shortest edit.
    x, y = math.cos(math.radians(16)), math.sin(math.radians(16))
    # At the exact end the cap and radial wall share a trim edge. Stay on the
    # wall, one degree before the end, and measure the cap separately.
    u, v = math.cos(math.radians(-1)), math.sin(math.radians(-1))
    return Study(
        dimensions={
            "travel": Dimension(travel, travel_step, "deg"),
            "clearance": Dimension(clearance, clearance_step),
        },
        cases=symmetric_cases(
            {"travel": travel_step, "clearance": clearance_step},
            [("travel", "clearance")],
        ),
        probes=(
            Probe("mount", "cover", (40, 0, -1), (40, 0, 1), 1),
            Probe("cover_top", "cover", (32, 0, 11), (32, 0, 13), 1),
            *mounting_holes(),
            Probe("roller_top", "roller", (32, 0, 4), (32, 0, 6), 1),
            Probe("roller_bottom", "roller", (32, 0, -3), (32, 0, -1), 1),
            Probe("roller_radius", "roller", (32, 0, 2), (32, 6, 2), 4),
            Probe(
                "inner_wall",
                "cover",
                (32 * x, 32 * y, 3),
                (24 * x, 24 * y, 3),
                4 + clearance,
                {"clearance": 1},
            ),
            Probe(
                "outer_wall",
                "cover",
                (32 * x, 32 * y, 3),
                (40 * x, 40 * y, 3),
                4 + clearance,
                {"clearance": 1},
            ),
            Probe(
                "inner_end",
                "cover",
                (32 * u, 32 * v, 3),
                (24 * u, 24 * v, 3),
                4 + clearance,
                {"clearance": 1},
                frame=RotationFrame("travel"),
            ),
            Probe(
                "side_clearance",
                "cover",
                (32 * u, 32 * v, 3),
                (40 * u, 40 * v, 3),
                4 + clearance,
                {"clearance": 1},
                frame=RotationFrame("travel"),
            ),
            Probe(
                "roof",
                "cover",
                (32.5, 0.5, 5),
                (32.5, 0.5, 8),
                clearance,
                {"clearance": 1},
            ),
            # Measure tangentially from the requested roller centre to the end cap.
            Probe(
                "end_cap",
                "cover",
                (32, 0, 3),
                (32, 8, 3),
                4 + clearance,
                {"clearance": 1},
                frame=RotationFrame("travel"),
            ),
        ),
        interfaces=(
            Interface(
                "at_rest",
                "roller",
                "cover",
                (32.5, 0.5, 4),
                (32.5, 0.5, 8),
                min_gap=1.2,
                max_gap=2,
            ),
        ),
        surfaces=(shoulders(),),
        rotations=(
            RotationClearance(
                "swing",
                "roller",
                "cover",
                (0, 0, 0),
                (0, 0, 1),
                travel="travel",
                min_gap_mm=1.0,
            ),
        ),
        build=builder,
        inputs=("guide_model.py", "guide_study.py", "shoulders.json"),
    )
