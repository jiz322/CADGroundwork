"""A milled web, raised annular seat, and fixed washer. All values are mm."""

import build123d as b
from cadwork import Study, Probe, Interface, Dimension, symmetric_cases
from cadwork.features import select


def cylinder(radius, height, z=0):
    return b.Solid.make_cylinder(radius, height, b.Plane((0, 0, z)))


def bracket(d, seat_follows_web):
    web = d["web"]
    seat = web + 1 if seat_follows_web else 5
    block = b.Solid.make_box(36, 24, web, b.Plane((-18, -12, 0)))
    target = dict(
        curve="LINE",
        support=["Plane", "Plane"],
        at=[0, -12, 4, 36],
        tangent=[1, 0, 0],
        motion={"web": [0, 0, 1, 0]},
    )
    (edge,) = select(block.wrapped, [target], {"web": web - 4})
    block = block.fillet(0.5, [b.Edge(edge)])
    plate = block.fuse(cylinder(7, seat)).cut(cylinder(d["bore"], 8, -1))
    washer = cylinder(5, 1, 5).cut(cylinder(3, 3, 4))
    return {"plate": plate, "washer": washer}


def design(seat_follows_web=False):
    return Study(
        dimensions={"web": Dimension(4, 0.3), "bore": Dimension(2.5, 0.2)},
        cases=symmetric_cases({"web": 0.2, "bore": 0.1}, [("web", "bore")]),
        build=lambda values: bracket(values, seat_follows_web),
        probes=(
            Probe("fixed_base", "plate", (10, 0, -0.5), (10, 0, 0.5), 0.5),
            Probe("web_top", "plate", (10, 0, 3.5), (10, 0, 4.5), 0.5, {"web": 1}),
            Probe("hole_radius", "plate", (2, 0, 2), (3, 0, 2), 0.5, {"bore": 1}),
            Probe("washer_top", "washer", (4, 0, 5.5), (4, 0, 6.5), 0.5),
        ),
        interfaces=(
            Interface(
                "seating", "plate", "washer", (4, 0, 4.5), (4, 0, 5.5), max_gap=0
            ),
        ),
        inputs=("model.py",),
    )
