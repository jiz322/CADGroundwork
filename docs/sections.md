# Section and profile checks

A drilled block can have the right height, an intact bolt seat and too little material behind the seat. Check the solid between features. Compare paired surfaces with the same datum. Inspect the rest of the outline for features the drawing did not anticipate.

## Try the guide blocks

From a checkout with the project dependencies installed, run the following commands in new output directories.

~~~sh
python -m cadwork run examples/sections/broken.py runs/section-control
python -m cadwork run examples/sections/study.py runs/section-repair
python -m cadwork compare runs/section-control runs/section-repair
python -m cadwork replay runs/section-control runs/section-repair
python -m cadwork inspect runs/section-control/nominal/base.step runs/section-review
~~~

The first command should exit 1. All three cases rebuild and the height probes pass. The [fixture](../examples/sections/fixture.py) has a 1 mm roof, material in the passage, a 1 mm mismatch and a 0.6 mm lip. The repair restores a 2 mm roof, clears the passage and aligns both tops. Check the two new stages in each result. The other stages keep their own verdicts.

## Start without a feature list

The `inspect` command keeps the parallel-plane search in `ledges.csv` and adds `lands.csv`. This second list needs only one planar patch. It records the area, centroid, adjacent faces, outer edges and shape hints. In a concave face the centroid may be outside the material. Locate a patch by its outline before placing a probe. Face numbers only identify this import.

| Hint | Rule on the outer boundary |
|---|---|
| `arc_and_line` | At least 25% circular or elliptical arc and 15% straight by length |
| `strip` | At least half straight and perimeter at least 24 times the width index |
| `small_end` | At least half straight and a direct neighbour with at least eight times the area |
| `rounded_end` | At least half straight and three or more adjoining cylinders |

The width index is twice the trimmed area divided by outer perimeter. Internal holes reduce area but their edges do not enter the length fractions. These heuristics also find useful seats and deliberate stops. They can miss spline trims and curved transitions. Review the source construction, edge angles and nearby material before assigning a function. Record a section, mate or load for a retained feature. Keep uncertain cases open.

## Declare checks before editing

~~~python
from cadwork import Section, SectionRay, SectionTrace

sections = (
    Section("roof", SectionRay("base", (2, 4, 3), (2, 4, 8), "wall"), min_mm=1.8),
    Section("open_path", SectionRay("base", (-1, 2.5, 3), (13, 2.5, 3), "clear")),
    Section("level",
            SectionRay("base", (2, 1, 8), (2, 1, 3)),
            SectionRay("guide", (2, 12, 8), (2, 12, 3)),
            min_mm=-0.05, max_mm=0.05),
)
traces = (
    SectionTrace("top", "base", (0.1, 1, 8), (11.9, 1, 8), (0, 0, -3),
                 count=60, window_mm=1, max_turn_deg=10, max_backtrack_mm=0.05),
)
~~~

Pass these tuples as `sections=` and `traces=` to [Study](studies.md). Keep the fixed datum and motion probes. A check can take `frame=RotationFrame("angle")` to rotate all its points and vectors with the degree control. The numbers here belong only to the example.

- **Depth** is the distance from a free origin to exactly one transverse entry. End inside the material. A second crossing, reverse direction, ambiguous edge or grazing hit fails. For two rays the reported value is the first measurement minus the second. Use equal stand-offs. For opposite faces on two halves, place both origins equally far from the split. Protect the absolute reference separately so growing both halves cannot pass unnoticed.
- **Wall** measures one continuous interval. Put both endpoints outside the material and bracket a single wall. It requires two unambiguous crossings and material at the midpoint. A second wall or an interrupted span fails. Sample both sides of the recess, its corners and mouth, including offsets close to the hardware perimeter. Pair these checks with installed `Interface` checks on the loaded and free sides.
- **Clear** requires one segment with both endpoints outside, no crossings and a positive distance beyond the kernel threshold. Declare one occurrence per check, without bounds. A line through a hole checks only that path. Sample the full moving envelope and check assembled interference separately.
- **Trace** uses a line of origins from start to end and a perpendicular ray vector. Every finite ray must enter one exterior surface and end inside. The test samples the quarter, middle and three-quarter points of each cell. It checks all three grids individually and again in spatial order. Missing or ambiguous readings fail a grid. The end stations are excluded, so check endpoints explicitly.

The trace uses projected surface normals to estimate tangent headings. It includes the chord between consecutive points so a step between parallel flats registers a turn. The largest sum of absolute changes in a window uses distance along the station line, independent of the measured surface length. `total_turn_deg` and `net_turn_deg` distinguish repeated turns from the end-to-end direction change. The optional backtrack bound limits the largest depth decrease after an earlier maximum. A 1e−10 mm allowance suppresses arithmetic noise on rotated flats. Orient the station line for increasing depth or split a deliberate crest into separate runs.

The results in `section_checks` and `trace_checks` include the actual positions, failures and worst measured windows. The declarations are part of the archived plan. `compare` requires matching checks and `replay` remeasures the nominal files against the later order. Missing optional stages in earlier runs are unassessed.

Repeat with a finer, differently spaced grid and offset planes. A defect between all rays can still escape. Neither a local turn nor a surface count establishes curvature continuity, minimum three-dimensional wall thickness, strength or tool access. Use the actual cross-section and moving neighbours to judge the worst locations.
