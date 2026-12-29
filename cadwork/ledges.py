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
