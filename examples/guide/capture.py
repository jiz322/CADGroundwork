"""Create a proposed shoulder baseline from the original drawing for review."""

import json
from pathlib import Path
import sys

from cadwork import ProtectedSurface
from guide_model import cover, shoulder_rays


def capture(path):
    patch = ProtectedSurface.capture("shoulders", "cover", cover(), shoulder_rays())
    rows = [
        json.dumps([s.point, s.normal], allow_nan=False) for s in patch.samples
    ]
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write("[\n  " + ",\n  ".join(rows) + "\n]\n")


if __name__ == "__main__":
    capture(Path(sys.argv[1]))
