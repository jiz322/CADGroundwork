"""Checks on native shapes and independent STEP readbacks."""

import hashlib
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.BRep import BRep_Tool
from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
from .edges import cast, shapes


def max_tolerance(shape):
    """Recorded kernel tolerances are not manufacturing allowances."""
    maximum = 0.0
    for kind, name in ((TopAbs_EDGE, "Edge"), (TopAbs_VERTEX, "Vertex")):
        objects = shapes(shape, kind)
        for i in range(1, objects.Extent() + 1):
            value = BRep_Tool.Tolerance_s(cast(name)(objects.FindKey(i)))
            if not math.isfinite(value):
                raise ValueError("Non-finite kernel tolerance")
            maximum = max(maximum, value)
    return maximum


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def volume(shape):
    mass = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, mass, 1e-7, True)
    result = mass.Mass()
    if not math.isfinite(result) or result < -1e-9:
        raise ValueError(f"Unreliable signed volume {result}")
    return max(0.0, result)


def validate(shape):
    if shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError("Null or invalid shape")
    it = TopExp_Explorer(shape, TopAbs_SOLID)
    if not it.More():
        raise ValueError("Missing solid")
    it.Next()
    if it.More() or not volume(shape):
        raise ValueError("Expected one positive-volume solid per occurrence")


def reopen(path):
    reader = STEPControl_Reader()
    if (
        reader.ReadFile(str(path)).value != 1
        or reader.NbRootsForTransfer() != 1
        or reader.TransferRoots() != 1
    ):
        raise ValueError(f"Expected one readable STEP root in {path}")
    shape = reader.OneShape()
    validate(shape)
    return shape


def crossing(shape, segment):
    """Distance to a single surface. Reject missing, end-point and multiple hits."""
    a, b = segment.start, segment.end
    length = math.dist(a, b)
    direction = gp_Dir(*(y - x for x, y in zip(a, b)))
    sensor = IntCurvesFace_ShapeIntersector()
    sensor.Load(shape, 1e-7)
    sensor.Perform(gp_Lin(gp_Pnt(*a), direction), 0.0, length)
    if not sensor.IsDone():
        raise ValueError("Surface intersection failed")
    hits = [sensor.WParameter(i + 1) for i in range(sensor.NbPnt())]
    if (
        not hits
        or not all(0 < h < length for h in hits)
        or max(hits) - min(hits) >= 1e-5
    ):
        raise ValueError(f"Expected one surface crossing, found {hits}")
    return sum(hits) / len(hits)


def overlap(first, second):
    op = BRepAlgoAPI_Common()
    from OCP.collections import List_TopoDS_Shape

    a, b = List_TopoDS_Shape(), List_TopoDS_Shape()
    a.Append(first)
    b.Append(second)
    op.SetArguments(a)
    op.SetTools(b)
    op.SetNonDestructive(True)
    op.SetRunParallel(False)
    op.Build()
    if (
        not op.IsDone()
        or op.Shape().IsNull()
        or not BRepCheck_Analyzer(op.Shape()).IsValid()
    ):
        raise ValueError("Unreliable Boolean common")
    return volume(op.Shape())
