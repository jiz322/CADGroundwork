# Editing a part while protecting its surfaces

The [roller guide](../examples/guide/BRIEF.md) separates three decisions. The drawing defines the original profile and poses. The builder decides which material to remove. The study measures the installed parts after STEP exchange. This keeps a square replacement from passing just because the roller moves freely.

## Construct the clearance

The approved blank has rounded ends, an R5 shoulder and an R1.25 bottom roll. The editable model builds this reference first. A round-ended blind channel follows a radius 32 mm centreline. Its half-width is the 4 mm roller radius plus the requested running gap. The same gap above the roller sets the roof.

~~~python
from cadwork import ArcSlot

cutter = ArcSlot(radius=32, half_width=4 + gap, start_deg=0, end_deg=travel)
cover = original.cut(cutter.tool(z_min=-1, z_max=5 + gap))
~~~

The slot lies in XY about the origin. Both angles use degrees from +X toward +Y. Either direction is allowed up to 180° of nonzero travel. The radius must exceed the half-width. Move the cutter to another frame with a rigid transformation if needed. The tool leaves both end caps circular. See [the complete builder](../examples/guide/guide_model.py).

## Protect an approved surface

Pick stable sections and rays from a known original. Each capture segment must pierce a single trimmed face away from boundaries, seams and tangencies. Coordinates are in the installed frame.

~~~python
from cadwork import ProtectedSurface

shoulder = ProtectedSurface.capture(
    "shoulders", "cover", original, rays,
    tolerance_mm=0.01, tolerance_deg=0.1,
)
~~~

For an existing single-solid STEP part, use the imported build123d shape as the reference. Store the resulting point and outward unit normal pairs with the drawing. Review and freeze them before editing. For the public example, run the following after installing CADGroundwork.

~~~sh
python examples/guide/capture.py proposed-shoulders.json
~~~

The capture script writes only to a new file. The [study](../examples/guide/guide_study.py) reads its approved [48 pairs](../examples/guide/shoulders.json) from a separate file in the source tree. It does not resample the candidate to define its own target. Use those pairs to build a tuple of `SurfaceSample(point, normal)` values, then supply `surfaces=(shoulder,)` to the study. The runner stores every target in the plan and detects changes when comparing two runs.

After reading each STEP solid, CADGroundwork searches along the stored normal in both directions, up to the greater of 0.05 mm and twice the specified position tolerance. A single interior crossing is required. The signed displacement is positive outward. The angle compares oriented normals, so a reversed surface fails. A missing, ambiguous or tangent crossing fails the sample. Inspect `surface_checks` in each result for coordinates and worst witnesses. Maxima cover measured points only. An empty set of measured points has null maxima.

These samples can miss edits elsewhere, including between two rays. Inspect representative sections and reflections. Use independent wall and volume checks for material loss. The drawing may also require curvature continuity, fatigue strength or visual acceptance, which point and normal agreement cannot establish.

## Check the end of travel

A fixed ray at the old end could miss a changed pocket. Attach a probe to the requested angle and measure the cap tangentially in the new pose.

~~~python
from cadwork import Dimension, Probe, RotationClearance, RotationFrame

travel = Dimension(32, 10, "deg")
gap = Dimension(1.5, 0.25)
cap = Probe("end_cap", "cover", (32, 0, 3), (32, 8, 3),
            5.5, {"clearance": 1}, frame=RotationFrame("travel"))
swing = RotationClearance(
    "swing", "roller", "cover", center=(0, 0, 0), axis=(0, 0, 1),
    travel="travel", min_gap_mm=1.0,
)
~~~

The study uses dimensions named `travel` and `clearance`, includes `cap` alongside fixed and moving probes, and declares `rotations=(swing,)`. The cap is 4 mm plus clearance from the final centre. A short groove can fail a sweep while an excessively long one can clear the sweep and still fail the cap measurement. The two radial probes stay one degree behind the end to avoid the trim edges where the end cap meets the walls.

A frame rotates a **measurement segment**. A rotation check rotates the **moving solid** about the installed axis. Use a right-handed axis and absolute angles from the as-built zero pose. The rotation starts at `start_deg` (default zero) and ends at the value of the travel control. Decreasing angles and multiple turns retain their direction. The fixed body never moves.

The checker measures minimum solid distance at the endpoints and an initial grid with spacing up to `max_step_deg` (default 5°, maximum 180°). For a gap between samples separated by angle Δ, every point on the rotating solid moves at most `2 R sin(|Δ| / 4)` from its nearer endpoint. R bounds the distances of the moving solid's bounding-box corners to the axis. Subtract this displacement and a numerical guard from the smaller endpoint clearance. Bisect when that lower bound is insufficient. The guard is the sum of both maximum edge or vertex tolerances plus 0.0000001 mm. These are numerical assumptions about the CAD kernel.

Inspect `rotation_checks` for the lowest measured distance, its pose, and the conservative interval bound. Contact, insufficient clearance and an unresolved bound all fail. A query can stop on the first failure. A sweep is limited to 4,097 samples. Only a positive gap can be specified. Treat a failed or unresolved result as a reason to inspect the design. This check covers one rigid pair, one axis and the declared travel. It omits tolerances of the physical assembly, deformation and multi-axis coordination.

## Edit a blend

In the [fairing example](../examples/fairing/study.py) the top and end lands must stay tangent to a reshaped nose. The designer controls the rise on a line from the chord midpoint toward the virtual sharp corner. The corner is 10 mm from the midpoint in this drawing.

~~~python
from cadwork import ConicBlend

profile = ConicBlend((0, 0, 12), (16, 0, 12), (16, 0, 0), rho=rise / 10)
edge = profile.edge()
~~~

The endpoints and their tangent lines stay fixed. A rational quadratic Bézier with weights `[1, rho / (1 - rho), 1]` puts the point at parameter 0.5 at the selected fraction of that line. Choose distinct, non-collinear points and a fraction strictly between 0 and 1. A CAD library's halfway point by arc length can differ from this parameter midpoint. The study checks the actual line intersection after exchange at rises of 3.5, 5 and 6.5 mm. The construction supplies tangent continuity at aligned lands. It makes no curvature-continuity guarantee.
