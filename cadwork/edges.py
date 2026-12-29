"""Inspect face normals across individual edges. Edge indices only identify this solid."""

import math
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopAbs import (
    TopAbs_FORWARD as FWD,
    TopAbs_REVERSED as REV,
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_SOLID,
)
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS


try:
    from OCP.collections import (
        IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap,
    )
except ImportError:
    from OCP.TopTools import TopTools_IndexedMapOfShape as ShapeMap


cast = lambda t: getattr(TopoDS, t + "_s", None) or getattr(TopoDS, t)
as_face, as_edge, as_solid = map(cast, ["Face", "Edge", "Solid"])


def shapes(obj, kind):
    m = ShapeMap()
    TopExp.MapShapes_s(obj, kind, m)
    return m


def direction(obj):
    return {FWD: 1, REV: -1}[obj.Orientation()]


def signed(turn, tol):
    """Turn of outward normals about the first face's directed coedge."""
    near = [i for i, (a, _) in enumerate(turn) if abs(a - 90.0) <= tol + 1.0e-9]
    # Crossings were refined by bisection. A remaining jump without an
    # in-band witness may be a singular parametric surface.
    lo = min(x[0] for x in turn)
    hi = max(x[0] for x in turn)
    idx = min(range(len(turn)), key=lambda j: abs(turn[j][0] - 90))
    if not near:
        if lo < 90.0 < hi:
            raise ValueError("normal jump across 90 without an in-band witness")
        return "other", "", idx
    directions = {turn[j][1] for j in near}
    kind = (
        "convex"
        if directions == {1}
        else ("concave" if directions == {-1} else "mixed")
    )
    return "sharp", kind, idx


def sample_edge(entry, uses, surfaces, tol):
    e = uses[0][1]
    if BRep_Tool.Degenerated_s(e):
        entry.update(status="degenerate", length_mm=0, reason="collapsed edge")
        return
    curve = BRepAdaptor_Curve(e)
    t0, t1 = curve.FirstParameter(), curve.LastParameter()

    def mark(q, frac):
        entry.update(
            x_mm=round(q.X(), 6),
            y_mm=round(q.Y(), 6),
            z_mm=round(q.Z(), 6),
            witness_fraction=round(frac, 9),
        )

    mark(curve.Value(0.5 * (t0 + t1)), 0.5)
    entry["length_mm"] = round(GCPnts_AbscissaPoint.Length_s(curve, 1e-6), 6)
    entry["curve"] = curve.GetType().name[8:]
    if len(uses) != 2:
        raise ValueError("edge use count " + str(len(uses)))
    ia, ea = uses[0]
    ib, eb = uses[1]
    fa, sa, an = surfaces[ia]
    fb, sb, bn = surfaces[ib]
    entry.update(face_a=ia, face_b=ib, surface_a=an, surface_b=bn)
    if ia == ib:
        if not BRep_Tool.IsClosed_s(e, fa):
            raise ValueError("repeated face without seam")
        entry.update(status="seam", reason="two uses in same periodic face")
        return
    orient = direction(ea)
    if direction(eb) != -orient:
        raise ValueError("inconsistent coedge directions")
    if not BRep_Tool.SameParameter_s(e):
        raise ValueError("edge parameterization differs")
    refs = [
        (BRepAdaptor_Curve2d(ee, f), s, direction(f), f)
        for ee, f, s in [(ea, fa, sa), (eb, fb, sb)]
    ]
    # On a cylinder closed by a plane perpendicular to its axis the two
    # normals are orthogonal analytically. A very short STEP trim can have
    # a poor derivative. Check that its orientation sign is still reliable.
    orthogonal_cap = False
    if {an, bn} == {"Plane", "Cylinder"}:
        plane, cylinder = (sa, sb) if an == "Plane" else (sb, sa)
        orthogonal_cap = (
            plane.Plane()
            .Axis()
            .Direction()
            .IsParallel(cylinder.Cylinder().Axis().Direction(), 1.0e-10)
        )
    p, v, q, u, w = gp_Pnt(), gp_Vec(), gp_Pnt(), gp_Vec(), gp_Vec()
    bound = max(2e-5, 2.5 * BRep_Tool.Tolerance_s(e))
    if not math.isfinite(bound) or bound > 0.05:
        raise ValueError("edge tolerance too large")
    deviation = 0.0
    seen = {}
    entry["projections"] = 0
    max_dot = 0.0

    def evaluate(frac):
        nonlocal deviation, max_dot
        if frac in seen:
            return seen[frac]
        t = t0 + (t1 - t0) * frac
        curve.D1(t, p, v)
        v.Normalize()
        normals = []
        for pc, s, normal_dir, f in refs:
            uv = pc.Value(t)
            s.D1(uv.X(), uv.Y(), q, u, w)
            if p.Distance(q) > bound:
                # A STEP pcurve may drift from the edge. Re-evaluate on the
                # same supporting surface, keeping the original error bound.
                proj = GeomAPI_ProjectPointOnSurf(
                    p,
                    BRep_Tool.Surface_s(f),
                    s.FirstUParameter(),
                    s.LastUParameter(),
                    s.FirstVParameter(),
                    s.LastVParameter(),
                    1e-8,
                )
                if not proj.NbPoints():
                    raise ValueError("surface projection failed")
                s.D1(*proj.LowerDistanceParameters(), q, u, w)
                entry["projections"] += 1
            deviation = max(deviation, p.Distance(q))
            if deviation > bound:
                raise ValueError("surface and edge disagree")
            n = u.Crossed(w)
            n.Normalize()
            max_dot = max(max_dot, abs(n.Dot(v)))
            if normal_dir < 0:
                n.Reverse()
            normals.append(n)
        a, b = normals
        angle = math.degrees(a.Angle(b))
        if not math.isfinite(angle):
            raise ValueError("bad normal angle")
        sign = orient * a.Crossed(b).Dot(v)
        if max_dot > 0.008 and not (orthogonal_cap and abs(sign) > 0.99):
            raise ValueError("surface normal not perpendicular to edge")
        seen[frac] = (angle, 1 if sign > 1.0e-7 else (-1 if sign < -1.0e-7 else 0))
        return seen[frac]

    evaluate(0.5)
    if not an == bn == "Plane":
        # A true zero-length endpoint may be singular. Sample inside the trim.
        n = (
            32
            if (
                "Spline" in an + bn + entry["curve"]
                or "Bezier" in an + bn + entry["curve"]
            )
            else 8
        )
        for k in range(n + 1):
            evaluate(max(0.0001, min(0.9999, k / n)))
        if max(r[0] for r in seen.values()) - min(r[0] for r in seen.values()) > 0.01:
            for k in range(1, 64):
                evaluate(k / 64)
        fractions = sorted(seen)
        for i, j in zip(fractions, fractions[1:]):
            if (evaluate(i)[0] - 90) * (evaluate(j)[0] - 90) < 0 and min(
                abs(evaluate(i)[0] - 90), abs(evaluate(j)[0] - 90)
            ) > 1e-6:
                lo, hi = i, j
                for _ in range(18):
                    mid = (lo + hi) * 0.5
                    if abs(evaluate(mid)[0] - 90) < 1e-6:
                        break
                    if (evaluate(lo)[0] - 90) * (evaluate(mid)[0] - 90) < 0:
                        hi = mid
                    else:
                        lo = mid
    turn = list(seen.values())
    xs = [x[0] for x in turn]
    entry.update(
        angle_min=round(min(xs), 6),
        angle_max=round(max(xs), 6),
        max_abs_tangent_dot=round(max_dot, 8),
        samples=len(turn),
        max_deviation_mm=round(deviation, 8),
    )
    try:
        status, kind, idx = signed(turn, tol)
    except ValueError:
        # Locate the narrowest bracket spanning the apparent discontinuity.
        ff = sorted(seen)
        _, frac = min(
            (j - i, 0.5 * (j + i))
            for i, j in zip(ff, ff[1:])
            if (seen[i][0] - 90) * (seen[j][0] - 90) < 0
        )
        mark(curve.Value(t0 + (t1 - t0) * frac), frac)
        raise
    frac = list(seen)[idx]
    entry.update(status=status, kind=kind, angle_witness=round(xs[idx], 6))
    mark(curve.Value(t0 + (t1 - t0) * frac), frac)
    if status == "sharp":
        entry.update(
            review="pending",
            reason=(
                "cost and functional review required"
                if entry.get("scope") != "reference"
                else "reference geometry only, verify real interface"
            ),
        )
        if max_dot > 0.008:
            entry["reason"] += " | short trim derivative warning, analytic cap"


def scan_solid(solid, tol=0.5, meta=None):
    """Yield one record per unique edge of this solid in its installed frame."""
    faces = shapes(solid, TopAbs_FACE)
    edges = shapes(solid, TopAbs_EDGE)
    incidences = [[] for _ in range(edges.Extent() + 1)]
    surfaces = {}
    for i in range(1, faces.Extent() + 1):
        f = as_face(faces.FindKey(i))
        s = BRepAdaptor_Surface(f)
        surfaces[i] = (f, s, s.GetType().name[8:])
        ex = TopExp_Explorer(f, TopAbs_EDGE)
        while ex.More():
            e = as_edge(ex.Current())
            j = edges.FindIndex(e)
            if j < 1:
                raise ValueError("face edge missing from solid")
            incidences[j].append((i, e))
            ex.Next()
    for j, uses in enumerate(incidences[1:], 1):
        row = dict(meta or {}, edge=j, kind="", review="", reason="", exception="")
        if meta:
            row["edge_id"] = f"{row['step_label']}:S{row['solid']}:E{j}"
        try:
            if not uses:
                raise ValueError("no faces on edge")
            sample_edge(row, uses, surfaces, tol)
        except Exception as err:
            row.update(
                status="unresolved",
                reason=(str(err) or type(err).__name__)[:170],
                review="pending",
            )
        yield row
