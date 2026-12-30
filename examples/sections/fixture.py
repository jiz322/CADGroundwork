"""A slotted pair of guide blocks. Both versions have the same adjustable base."""

import build123d as b

from cadwork import (
    Dimension,
    Probe,
    Section,
    SectionRay,
    SectionTrace,
    Study,
    symmetric_cases,
)


def order(repair):
    def build(values):
        # The foot grows downwards. The pocket ceiling, side passage and
        # top edges are judged independently of the commanded dimension.
        d = values["foot"]
        base = b.Solid.make_box(12, 8, 6 + d).translate((0, 0, -d))
        guide = b.Solid.make_box(12, 8, (6 if repair else 5) + d).translate((0, 11, -d))
        cutter = b.Solid.make_box(14, 4, 2 if repair else 3).translate((-1, 2, 2))
        base = base.cut(cutter)
        if not repair:
            # A remaining lip, an interrupted clearance path and a recessed mate.
            base = base.fuse(b.Solid.make_box(2, 8, 0.6).translate((5, 0, 6)))
            base = base.fuse(b.Solid.make_box(1, 1, 3).translate((5, 2, 2)))
        return {"base": base, "guide": guide}

    return Study(
        dimensions={"foot": Dimension(2, 0.5)},
        cases=symmetric_cases({"foot": 0.5}),
        probes=(
            Probe("datum", "base", (1, 1, 7), (1, 1, 5.5), 1),
            Probe("underside", "base", (1, 1, 0), (1, 1, -4), 2, {"foot": 1}),
        ),
        interfaces=(),
        build=build,
        inputs=("fixture.py",),
        sections=(
            Section(
                "roof", SectionRay("base", (2, 4, 3), (2, 4, 8), "wall"), min_mm=1.8
            ),
            Section("passage", SectionRay("base", (-1, 2.5, 3), (13, 2.5, 3), "clear")),
            Section(
                "level",
                SectionRay("base", (2, 1, 8), (2, 1, 3)),
                SectionRay("guide", (2, 12, 8), (2, 12, 3)),
                min_mm=-0.05,
                max_mm=0.05,
            ),
        ),
        traces=(
            SectionTrace(
                "top",
                "base",
                (0.1, 1, 8),
                (11.9, 1, 8),
                (0, 0, -3),
                count=60,
                window_mm=1,
                max_turn_deg=10,
                max_backtrack_mm=0.05,
            ),
        ),
    )
