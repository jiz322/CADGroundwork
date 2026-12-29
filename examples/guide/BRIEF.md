# Increase the travel of a guarded roller

> Give the roller more travel without losing the rounded shoulders on the
> cover. The mounting holes and the roller stay where they are. Cut only the
> clearance channel from the underside. I also need to tune the gap.

## Drawing

Use millimetres and degrees. Looking down from +Z, measure angles from +X
toward +Y about the origin. The roller is a radius 4 cylinder from Z = −2 to
5. Its centre starts at (32, 0) and travels on a radius 32 arc.

The reference is `cover()` in [guide_model.py](guide_model.py). Its plan
follows the same arc from −22° to 80° with 12 mm on either side and round
ends. Its base is at Z = 0 and its top at Z = 12. Keep the R5 upper blend
and R1.25 lower roll around the entire rim. Each end has a centred Ø4.5
through hole with an Ø8.5 counterbore 4 mm deep from above.

## First order

- Set travel to 32° and the design gap to 1.5 mm. Exercise travel ±10°
  and gap ±0.25 mm, including nominal and all four paired corners.
- Cut a round-ended channel from 0° to the requested travel. Offset its
  sides, ends and roof from the roller by the requested gap. Keep the
  reference drawing fixed when the order changes.
- Keep the design editable over 20° to 58° of travel and 1.2 to 2.0 mm of
  gap. The nine cases only exercise part of that range.

## Evidence for review

Measure each installed STEP pair. At the final roller centre, look along the
forward tangent at Z = 3. The end wall should be one roller radius plus the
gap away. The roof should be one gap above the roller. Check fixed datums
and require at least 1.0 mm of separation from the cover throughout rotation
from zero to the requested angle. A short channel can strike the roller even
when it fits at rest. An oversized channel can clear the roller yet fail the
end-wall requirement.

Capture 48 points and outward normals from the uncut reference using
`shoulder_rays()`. Allow at most 0.01 mm displacement along each reference
normal and 0.1° change in direction. A missing sample fails the check.
Compare the simpler `squared` variant with `build` under identical requirements.
Both use the same cutter. The square rims should fail the shoulder check even
if the channel and moving clearance pass.

The model assumes rigid parts and ideal rotation. The witnesses sample the
surface and cannot certify the whole finish. Return the solids for visual
review. Fasteners, supports, cutter access, tolerances and load capacity need
separate review before manufacture.
