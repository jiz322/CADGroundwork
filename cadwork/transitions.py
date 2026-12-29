"""Summarize surface transitions, narrow faces and junctions in a single solid."""

from collections import Counter, defaultdict
import math
from . import edges as sc
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_VERTEX
from OCP.BRepAdaptor import BRepAdaptor_Curve


def label(r):
    s = r["status"]
    if s in ("seam", "degenerate", "unresolved"):
        return s
    if s == "sharp":
        return "right"
    a = r["angle_max"]
    return (
        "tangent_candidate"
        if a <= 0.5
        else (
            "small_turn"
            if a < 5
            else "moderate" if a < 30 else "oblique" if a < 89.5 else "over_90"
        )
    )


def plus(dst, r):
    x = label(r)
    dst[x] += 1
    dst[x + "_mm"] += r.get("length_mm", 0)
    if x in ("moderate", "oblique", "right", "over_90"):
        dst["crease"] += 1
        dst["crease_mm"] += r["length_mm"]
    if 0 < r.get("length_mm", 0) < 0.20:
        dst["short"] += 1


def describe(solid, rows):
    faces = sc.shapes(solid, sc.TopAbs_FACE)
    edges = sc.shapes(solid, sc.TopAbs_EDGE)
    vs = sc.shapes(solid, TopAbs_VERTEX)
    buckets = defaultdict(list)
    hubs = defaultdict(list)
    counts = Counter()
    for r in rows:
        plus(counts, r)
        if "face_b" not in r:
            continue
        for f in set([r["face_a"], r["face_b"]]):
            buckets[f].append(r)
        if label(r) in ("moderate", "oblique", "right", "over_90"):
            v = sc.shapes(edges.FindKey(r["edge"]), TopAbs_VERTEX)
            for j in range(1, v.Extent() + 1):
                hubs[vs.FindIndex(v.FindKey(j))].append(r["edge"])
    out = []
    for i, records in buckets.items():
        f = sc.as_face(faces.FindKey(i))
        s = sc.BRepAdaptor_Surface(f)
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        a = abs(g.Mass())
        perim = sum(
            x.get("length_mm", 0) * (2 if x["status"] == "seam" else 1) for x in records
        )
        w = 2 * a / max(perim, 1.0e-10)
        kind = s.GetType().name[8:]
        r = (
            s.Cylinder().Radius()
            if kind == "Cylinder"
            else s.Torus().MinorRadius() if kind == "Torus" else None
        )
        tangent = [x for x in records if label(x) == "tangent_candidate"]
        sharp = [
            x
            for x in records
            if label(x) in ("moderate", "oblique", "right", "over_90")
        ]
        tags = []
        if w < 0.35:
            tags.append("narrow")
        if r and len(tangent) >= 2:
            tags.append("analytic_run")
            if r <= 0.25:
                tags.append("small_radius")
            if r >= 1.0:
                tags.append("large_radius")
        if kind in ("BezierSurface", "BSplineSurface") and len(tangent) >= 2:
            tags.append("freeform_run")
        # Facing parallel creases on same planar land, given comparable span and axial overlap.
        pair = ""
        if kind == "Plane" and len(sharp) >= 2:
            rails = []
            for x in sorted(sharp, key=lambda x: -x["length_mm"])[:20]:
                if x["curve"] != "Line" or x["length_mm"] < 0.8:
                    continue
                cv = BRepAdaptor_Curve(sc.as_edge(edges.FindKey(x["edge"])))
                u = cv.Line().Direction()
                m = cv.Value((cv.FirstParameter() + cv.LastParameter()) / 2)
                for z, ax, o in rails:
                    if abs(u.Dot(ax)) < 0.99999:
                        continue
                    diff = sc.gp_Vec(m, o)
                    along = abs(diff.Dot(sc.gp_Vec(ax)))
                    gap = math.sqrt(max(0, diff.SquareMagnitude() - along * along))
                    if 0.02 < gap < min(
                        9, min(x["length_mm"], z["length_mm"]) * 0.55
                    ) and along < 0.25 * (x["length_mm"] + z["length_mm"]):
                        pair = f"{x['edge']} {z['edge']}"
                        tags.append("opposed_rails")
                        break
                if pair:
                    break
                rails.append((x, u, m))
        counts.update(tags)
        center = g.CentreOfMass().Coord()
        out.append(
            [i, kind, a, w, r, len(tangent), len(sharp), pair, " ".join(tags), *center]
        )
    corners = [
        (
            i,
            *sc.BRep_Tool.Pnt_s(sc.cast("Vertex")(vs.FindKey(i))).Coord(),
            " ".join(map(str, es)),
        )
        for i, es in hubs.items()
        if len(es) >= 3
    ]
    counts["junctions"] = len(corners)
    return counts, out, corners
