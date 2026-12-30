# A study in Python

See the executable [seat model](../examples/seat/model.py). The CLI loads a trusted Python file defining one `study` object. Use one CLI process per study. Keep the builder and the expectations separate so that a construction error cannot automatically redefine the check.

## Data model

| Field | Meaning |
|---|---|
| `dimensions` | Names mapped to `Dimension(nominal, max_delta, unit)`. The limit is an input bound. Units are `"mm"` (default) or `"deg"`. |
| `cases` | Names mapped to signed changes from nominal in each parameter’s own units. The runner adds the unchanged case. `symmetric_cases` generates singles and four corners of each specified pair. Preserve earlier failures explicitly. |
| `build(values)` | Receives read-only **absolute** dimensions. Return a dictionary of build123d shapes in installed coordinates. Each named part must contain one valid solid. The occurrence names must match the union referenced by all checks. |
| `probes` | A tuple of `Probe(name, part, start, end, distance, motion, tolerance, frame)`. Use a short segment crossing one physical face. Distance in mm is measured from start toward end. Expected distance equals nominal distance plus the sum of each signed change times its coefficient. Set `frame=RotationFrame("angle")` to rotate the segment with a degree control. Omit both motion and frame for a fixed datum. |
| `interfaces` | A tuple of `Interface(name, first, second, start, end, min_gap, max_gap, tolerance, max_overlap_mm3)`. Point the segment from inside the first part into the second. The signed gap equals the entry distance of the second minus the exit distance of the first. |
| `inputs` | Additional source and data paths relative to the study. List imported helper modules and model inputs. The runner fingerprints the study, declared inputs and package files and checks them again at completion. |
| `surfaces` | Optional tuple of `ProtectedSurface` groups. Freeze reference points, outward normals and tolerances before editing. |
| `rotations` | Optional tuple of `RotationClearance` checks between moving and fixed parts. Each uses a degree control for its absolute end angle. |
| `sections` | Optional tuple of [Section](sections.md) checks. Bound a depth, one intact wall or the difference between two measurements. Check an empty path with a clear ray. |
| `traces` | Optional tuple of [SectionTrace](sections.md) checks on exterior profiles. Report the worst turn in a fixed window, overall turn and reverse displacement. |

The [redesign guide](redesign.md) explains how to build the profile and select surface, end-wall and motion checks. The [roller example](../examples/guide/guide_study.py) supplies a full study.

Use distinct file-safe names. Every parameter needs a test and a measured response. Include a fixed datum. A shared input can contribute to many probes. For example a pocket wall whose position is width minus thickness uses `{"width": 1, "thickness": -1}` along the positive axis. Nonlinear movements require explicit case-specific checks or a different measuring model.

The default distance tolerance is 0.00002 mm and the default overlap allowance is 1e-8 mm³. They are numerical screening settings. Set them intentionally for each study. A nameplate tolerance, a kernel tolerance and a measured fit have different meanings. With `max_gap=0` the check requires contact within the declared tolerance. Leaving the upper bound absent permits separation. A positive lower bound requests clearance. The runner also checks common volume on the whole pair. It cannot detect missing support away from the sampled locations or judge unlisted neighbours.

## Moving feature references

`cadwork.features.select(shape, targets, delta, frame)` accepts a native Open CASCADE shape and returns ordered native edges. A target stores curve type, a pair of supporting surface types, a unit tangent, and `at=[x,y,z,length]` at nominal. Each `motion` coefficient is a four-vector of changes per mm. Supply the full set of signed changes referenced in the targets, including zeros. The optional 4×4 local-to-world transform must be rigid.

Use drawing formulas where available. For a calibrated edge, trace small controlled changes, record derivatives, then challenge both signs and coupled edits beyond the calibration samples. This local approximation can fail when topology changes. Duplicate, missing, ambiguous and unsupported matches stop construction. The function does not choose the fillet radius.

## Read the evidence

- `plan.json` records parameters, cases, probes, fit limits, environment and file hashes. `report.json` contains per-case results and the plan digest. Open each case folder for STEP, native and exchanged volume, maximum edge or vertex tolerance, sections, pair overlap and signed gaps. Construction errors keep a traceback.
- `run` returns 1 for a failed declared check or changed inputs. Missing interfaces, surfaces, rotations, sections or traces produce an unassessed stage. An executable run never grants release.
- Millimetre-only results retain `delta_mm` and `values_mm`. Studies with degree controls use `delta`, `values` and a `units` map instead. All reported probe distances and coordinates stay in mm.
- `replay PARENT CANDIDATE` reads the two runs, checks their integrity, then measures both nominal STEP sets against the candidate's nominal requirements. No builder code runs. Occurrence names must match. Check the failed names, rotation margins and `protected_samples_unchanged`. Exit code 1 means the candidate failed a nominal requirement. An earlier design may fail the revised order. Review each run separately for off-nominal results and any changes to the requirements.
- `compare` checks archived plan and STEP hashes, case coverage and exact agreement on controls. It lists repairs, lost passes, failures and unassessed checks by stage, including the nominal case. Changes to engine or environment are flagged. Inspect those before attributing improvements. It cannot verify that a code change preserved all unspecified geometry.
- `inspect` takes one STEP solid. It lists candidate ledges, angles, narrow faces and junctions. Edge numbers are local to this readback. Review the original sections before deciding which features matter. The ledge search considers parallel same-facing planes with at least 8 mm² of area, offsets 0.025–2 mm and up to three intervening faces. Curved or remote transitions need other checks.

Use project tools for complete assemblies, coupled motion and loads. Keep all failed attempts. An independent reviewer should use separate sections or another method derived from the drawing.
