"""Change an asymmetric nose while keeping the two tangent lands in place."""

import build123d as b
from cadwork import ConicBlend, Dimension, Probe, Study, symmetric_cases


def build(values):
    # The virtual sharp corner is 10 mm from the midpoint of the 16 by 12 chord.
    nose = ConicBlend((0, 0, 12), (16, 0, 12), (16, 0, 0), values["rise"] / 10)
    back = [nose.end, (16, 0, -4), (-9, 0, -4), (-9, 0, 12), nose.start]
    lands = [b.Edge.make_line(p, q) for p, q in zip(back, back[1:])]
    section = b.Face(b.Wire([nose.edge(), *lands]))
    return {"fairing": b.Solid.extrude(section, (0, 20, 0))}


study = Study(
    dimensions={"rise": Dimension(5, 1.5)},
    cases=symmetric_cases({"rise": 1.5}),
    probes=(
        Probe("profile", "fairing", (8, 10, 6), (16, 10, 12), 5, {"rise": 1}),
        Probe("top_land", "fairing", (-2, 10, 10), (-2, 10, 14), 2),
        Probe("end_land", "fairing", (14, 10, -2), (18, 10, -2), 2),
    ),
    interfaces=(),
    build=build,
)
