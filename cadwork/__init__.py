"""Small, executable engineering contracts for parametric CAD changes."""

from .construction import ArcSlot, ConicBlend
from .motion import RotationClearance
from .study import Dimension, Interface, Probe, RotationFrame, Study, symmetric_cases
from .surfaces import ProtectedSurface, SurfaceSample
from .sections import Section, SectionRay, SectionTrace

__all__ = [
    "ArcSlot",
    "ConicBlend",
    "Dimension",
    "Interface",
    "Probe",
    "ProtectedSurface",
    "RotationClearance",
    "RotationFrame",
    "Section",
    "SectionRay",
    "SectionTrace",
    "Study",
    "SurfaceSample",
    "symmetric_cases",
]
__version__ = "0.3.0"
