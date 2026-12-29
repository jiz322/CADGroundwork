"""Locate moving edge targets by local geometry and supporting surface types."""

import build123d as b
import numpy as np
from scipy.spatial import cKDTree
from . import edges as sc


def faces(shape):
    return sc.shapes(shape, sc.TopAbs_FACE)


def edges(shape):
    return sc.shapes(shape, sc.TopAbs_EDGE)


def supports(shape, chosen):
    # Only topology within this feature step is used. No edge ordinals persist.
    table = sc.ShapeMap()
    for e in chosen:
        table.Add(e)
    if table.Extent() != len(chosen):
        raise ValueError("Duplicate fillet target")
    found = [[] for _ in chosen]
    fm = faces(shape)
    for i in range(1, fm.Extent() + 1):
        face = sc.as_face(fm.FindKey(i))
        it = sc.TopExp_Explorer(face, sc.TopAbs_EDGE)
        while it.More():
            k = table.FindIndex(it.Current())
            if k:
                found[k - 1].append(sc.BRepAdaptor_Surface(face).GetType().name[8:])
            it.Next()
    return [sorted(pair) for pair in found]


def expected(t, delta):
    result = np.array(t["at"], dtype=float)
    for k, v in t["motion"].items():
        result += delta[k] * np.array(v)
    return result


def select(
    shape,
    targets,
    delta,
    frame=None,
    *,
    position_mm=0.025,
    length_mm=0.06,
    min_dot=0.995,
):
    """Return native edges in target order. All tests are in mm and the local frame is rigid."""
    frame = np.eye(4) if frame is None else np.asarray(frame, dtype=float)
    if (
        frame.shape != (4, 4)
        or not np.isfinite(frame).all()
        or not np.allclose(frame[3], (0, 0, 0, 1))
        or not np.allclose(
            frame[:3, :3].T @ frame[:3, :3], np.eye(3), atol=1e-8, rtol=0
        )
    ):
        raise ValueError("Expected an orthonormal frame")
    if not targets or not (
        0 < position_mm < np.inf and 0 < length_mm < np.inf and 0 < min_dot <= 1
    ):
        raise ValueError("Empty selection or invalid search tolerances")
    m = edges(shape)
    curves = []
    approx = []
    variable = []
    for j in range(1, m.Extent() + 1):
        e = sc.as_edge(m.FindKey(j))
        if sc.BRep_Tool.Degenerated_s(e):
            continue
        c = sc.BRepAdaptor_Curve(e)
        if c.GetType().name not in ("GeomAbs_Line", "GeomAbs_Circle"):
            variable.append(len(curves))
        curves.append(e)
        approx.append(c.Value(0.5 * (c.FirstParameter() + c.LastParameter())).Coord())
    tree = cKDTree(approx)
    hits = []
    for t in targets:
        x, y, z, length = expected(t, delta)
        pos = frame[:3, :] @ [x, y, z, 1]
        tangent = frame[:3, :3] @ t["tangent"]
        if (
            not np.all(np.isfinite(pos))
            or not 0 < length < np.inf
            or not np.isclose(np.linalg.norm(tangent), 1.0)
        ):
            raise ValueError("Invalid edge target")
        # The middle parameter on an ellipse or spline need not bisect arc length.
        ids = (
            variable
            if t["curve"] not in ("CIRCLE", "LINE")
            else tree.query_ball_point(pos, position_mm + 1e-6)
        )
        matches = []
        for j in ids:
            e = b.Edge(curves[j])
            if e.geom_type.name != t["curve"] or abs(e.length - length) > length_mm:
                continue
            if np.linalg.norm(np.array(tuple(e @ 0.5)) - pos) > position_mm:
                continue
            if abs(tangent @ np.array(tuple(e.tangent_at(0.5)))) < min_dot:
                continue
            matches.append(curves[j])
        # Close parallel edges can have different neighbours. Use the complete
        # signature before deciding uniqueness. Never rank by proximity.
        if len(matches) > 1:
            matches = [
                candidate
                for candidate, pair in zip(matches, supports(shape, matches))
                if len(pair) == 2 and pair == sorted(t["support"])
            ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected one {t['curve']} at {x,y,z}, got {len(matches)}"
            )
        hits.extend(matches)
    for t, pair in zip(targets, supports(shape, hits)):
        if len(pair) != 2 or sorted(t["support"]) != pair:
            raise ValueError(f"Wrong supports for {t['at']}: {pair}")
    return hits
