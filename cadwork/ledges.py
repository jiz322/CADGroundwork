"""Rank candidate shallow ledges, even if small fillets already cover both corners."""

import math
from collections import defaultdict
from itertools import combinations
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.collections import (
    IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as TopTools_IndexedMapOfShape,
)


HEADER = "part face_a face_b offset_mm min_area_mm2 links via connection x_mm y_mm z_mm".split()
LAND_HEADER = (
    "face reason area_mm2 width_index_mm arc_fraction straight_fraction "
    "outer_edges neighbors centroid_x_mm centroid_y_mm centroid_z_mm"
).split()


def lands(shape, rows, faces):
    """Find single planar patches, including caps left on inclined skin.

    Only the outer wire contributes to the boundary fractions. A circular
    hole through a rectangular plate should not turn its top into an arc cap.
    These are review prompts, never an instruction to remove material.
    """
    from OCP.BRepTools import BRepTools
    from .edges import as_face, shapes

    face_map = shapes(shape, TopAbs_FACE)
    edge_map = shapes(shape, TopAbs_EDGE)
    by_edge = {r["edge"]: r for r in rows}
    areas = {f[0]: f[2] for f in faces}
    cylinders = {f[0] for f in faces if f[1] == "Cylinder"}
    for i, kind, area, _, _, _, _, _, _, *center in faces:
        if kind != "Plane":
            continue
        wire = BRepTools.OuterWire_s(as_face(face_map.FindKey(i)))
        edges = shapes(wire, TopAbs_EDGE)
        ids = [
            edge_map.FindIndex(edges.FindKey(j)) for j in range(1, edges.Extent() + 1)
        ]
        lengths = defaultdict(float)
        adjacent = set()
        for edge in ids:
            r = by_edge[edge]
            lengths[r.get("curve")] += r.get("length_mm", 0)
            adjacent.update(r[k] for k in ("face_a", "face_b") if k in r)
        adjacent.discard(i)
        perimeter = sum(lengths.values())
        if not perimeter:
            continue
        arcs = (lengths["Circle"] + lengths["Ellipse"]) / perimeter
        lines = lengths["Line"] / perimeter
        width = 2 * area / perimeter
        tags = []
        if arcs >= 0.25 and lines >= 0.15:
            tags.append("arc_and_line")
        if lines >= 0.5 and perimeter >= 24 * width:
            tags.append("strip")
        if lines >= 0.5 and any(areas.get(j, 0) >= 8 * area for j in adjacent):
            tags.append("small_end")
        if lines >= 0.5 and len(adjacent & cylinders) >= 3:
            tags.append("rounded_end")
        if tags:
            yield [
                i,
                " ".join(tags),
                area,
                width,
                arcs,
                lines,
                " ".join(map(str, ids)),
                " ".join(map(str, sorted(adjacent))),
                *center,
            ]


def flag(shape, name, minimum=0.025, maximum=2.0, area=8.0, depth=4):
    """Same-facing parallel patches separated by one to three local transition faces."""
    planes = {}
    middle = {}
    types = {}
    normals = {}
    graph = defaultdict(set)
    faces, edges = TopTools_IndexedMapOfShape(), TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, faces)
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    incidence = defaultdict(set)
    for i in range(1, faces.Extent() + 1):
        f = TopoDS.Face(faces.FindKey(i))
        surface = BRepAdaptor_Surface(f)
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        center = g.CentreOfMass().Coord()
        middle[i] = center
        types[i] = surface.GetType().name[8:]
        if types[i] == "Plane":
            normal = surface.Plane().Axis().Direction().Coord()
            if f.Orientation() == TopAbs_REVERSED:
                normal = tuple(-x for x in normal)
            normals[i] = normal
            if g.Mass() >= area:
                planes[i] = (center, normal, g.Mass())
        it = TopExp_Explorer(f, TopAbs_EDGE)
        while it.More():
            incidence[edges.FindIndex(it.Current())].add(i)
            it.Next()
    for pair in incidence.values():
        for a, b in combinations(pair, 2):
            graph[a].add(b)
            graph[b].add(a)
    for i, (p, n, size) in planes.items():
        seen = {i}
        queue = [(i, ())]
        for end, way in queue:
            if len(way) >= depth:
                continue
            for j in sorted(graph[end]):
                if j in seen:
                    continue
                seen.add(j)
                queue.append((j, way + (j,)))
                if j <= i or j not in planes or not way:
                    continue
                v, d, s = planes[j]
                if sum(a * b for a, b in zip(n, d)) < math.cos(math.radians(0.02)):
                    continue
                offset = abs(sum((a - b) * c for a, b, c in zip(p, v, n)))
                if minimum <= offset <= maximum:
                    walls = [
                        w
                        for w in way
                        if w in normals
                        and abs(sum(a * b for a, b in zip(n, normals[w]))) < 0.035
                    ]
                    via = walls[0] if walls else way[len(way) // 2]
                    kind = "square wall" if walls else "/".join(types[w] for w in way)
                    yield [
                        name,
                        i,
                        j,
                        round(offset, 5),
                        round(min(size, s), 3),
                        len(way) + 1,
                        "/".join(map(str, way)),
                        kind,
                        *[round(x, 4) for x in middle[via]],
                    ]
