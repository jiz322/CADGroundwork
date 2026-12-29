# A second order for the roller guard

The roller follows the [drawing](BRIEF.md) on a 32 mm arc about +Z from
(32, 0). At 51.5° it should strike the original cover. A 1.7 mm gap calls
for a 5.7 mm channel half-width and a roof at Z = 6.7 mm. Reject any loss
of mounting seat area or sweep clearance below 1.0 mm.

[revision.py](revision.py) changes only the nominal values and steps passed
to `order`. Both orders share the model, checks and approved samples.
Run from the repository root with CAD dependencies and fresh output names.

```sh
python -B -m cadwork run examples/guide/study.py runs/guide_first
python -B -m cadwork run examples/guide/revision.py runs/guide_second
python -B -m cadwork replay runs/guide_first runs/guide_second
```

Each row covers all nine combinations. Check `inputs_unchanged` and
`declared_checks_passed` in each `report.json`. The grids differ, so read
them separately. Each case includes `result.json`, `cover.step` and `roller.step`.

| Order | Travel (°) | Gap (mm) | Cases passed | Least sampled gap | Lowest sweep bound |
|---|---|---|---|---|---|
| First | 22, 32, 42 | 1.25, 1.50, 1.75 | 9/9 | 1.25 mm | 1.01246 mm |
| Second | 45, 51.5, 58 | 1.50, 1.70, 1.90 | 9/9 | 1.50 mm | 1.10488 mm |

Each of the 18 cases passed native and STEP checks, at-rest fit and all
48 shoulder checks. All 29 dimensional probes passed in every case.
They cover the two mounting holes and seats (18), roller (3), cover
height and base (2), and channel (6). The second order's lowest bound
occurred at 45° and 1.5 mm. It includes an allowance
for motion between samples and numerical error.

As a separate check, rotate each nominal STEP roller by 51.5° about world Z
and intersect it with its cover. Overlap fell from 251.33 mm³ to zero.
Across all 18 STEP pairs the cylindrical walls matched radii 28 − gap and
36 + gap. Both counterbore seats stayed centred at the drawing positions
with 40.8407 mm² each at Z = 8. The larger nominal cut removes an extra
985.22 mm³. Check stiffness under load before manufacture.

The successor needed under a minute of setup and no design assistance or
geometry retries. Concurrent framework edits invalidated two first-order
runs. The maintainer paused edits for an 18-second replay of both orders
with matching engine hashes (Python 3.11.5, build123d 0.14.0, OCP 8.0.1.1).
The maintainer later added mounting, side and roller probes without changing
geometry or targets. Both orders passed again. The intersection and area
checks above were separate.

An independent reviewer recovered the blank volume from all 18 exported
covers by adding back the swept cutter volume. The result matched the
rounded blank calculated from the drawing to within 0.001 mm³. Additional
checks now catch a shortened roller, an extra top recess and a cut into the
inner wall. At the exact cap seam one radial measurement missed the face in
the 51.5° model. It now measures the wall one degree before the cap. The
end probe still measures the commanded angle.

Human review remains open. Shoulder samples cannot establish the
entire finish. Hold hardware release pending tolerances, fasteners, support,
loads and cutter access.
