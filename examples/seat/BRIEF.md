# Keep the washer supported when the plate gets thinner

> I want to try a thinner plate to save material. The washer belongs to a fixed stack. Keep it where it is and make sure the plate still supports it. I also need to tune the through-hole radius independently.

## Drawing inputs

All coordinates are in mm. The web is 36 × 24, centred on the Z axis with its base on Z = 0. Its nominal thickness is 4. Round the lower-Y top web edge with a 0.5 radius. The central boss has a 7 mm outer radius and a 2.5 mm through-hole radius. The washer spans radii 3 to 5 and occupies Z = 5 to 6.

## Acceptance

- Change thickness by ±0.2 and hole radius by ±0.1. Include the four combined settings and nominal.
- Check the web at X = 10, the base, the hole radius and the installed washer top. Check seated contact at X = 4, Y = 0 and reject any whole-pair interference above the numerical allowance.
- Return editable source and STEP for both parts. Show one valid rebuild that loses contact, then repair the construction and replay the same cases. Treat the section as a sample. Leave strength and hardware approval open.

## Review the result

The [moving seat](broken.py) ties the boss height to web thickness. Its thinner variant leaves the washer 0.2 mm above the metal. A Boolean intersection alone misses that failure. The [repair](study.py) holds the boss surface at the underside of the washer. Both variants use the same [probes and interface](model.py).
