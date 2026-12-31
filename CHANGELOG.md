# CADGroundwork 0.4.0

## Start a design in chat

- Open a source checkout in a coding agent that follows AGENTS.md and say [“Start a new project.”](README.md#start-a-design) The agent helps write the brief and selects the new project. No terminal work is required from the designer.
- Start from a description or bring CAD, drawings and images. Selected files are copied into `reference/` and indexed for planning. Native model editing and automatic recovery of feature history remain outside the scope of setup.
- The optional `cadgroundwork start` helper creates a private project under `local/` and updates the workspace selection. Existing `init` and `cadbrief` commands remain available.
- Ask an agent to [plan the next iteration](README.md#plan-the-next-iteration). New projects include planning instructions and a feedback folder. The offline `cadgroundwork plan [PROJECT]` command locates the current handoff, review and grouped feedback without starting a build.

# CADGroundwork 0.3.0

## Mechanical design across iterations

- CADBrief is now [CADGroundwork](https://github.com/jiz322/CADGroundwork). The new `cadgroundwork` command and the existing `cadbrief` command share one entry point. The Python distribution remains `cadbrief` and imports remain under `cadwork`.
- Inspect individual planar ends, strips and partial caps in `lands.csv`. The parallel ledge search remains unchanged.
- Check [wall thickness, clear passages, relative depths and sampled profile turns](docs/sections.md) on STEP readback. The [guide blocks](examples/sections/fixture.py) show a blocked passage, a thin roof, uneven tops and a lip that the original height probes miss.
- Use `Section`, `SectionRay` and `SectionTrace` in a study. Runs, comparisons and nominal replay include the optional `sections` and `traces` stages. Readers of the stage summary should accept both new keys. Older archives without these checks remain unassessed for both.

# CADBrief 0.2.0

## Editable geometry and preserved surfaces

- Build round-ended arced slots with `ArcSlot` and asymmetric tangent blends with `ConicBlend`.
- Keep approved positions and outward normals in a `ProtectedSurface` and inspect each returned STEP solid. The report separates missing witnesses, displacement and normal change.
- Declare degree inputs alongside millimetres. A `RotationFrame` places a probe at the commanded angle. A `RotationClearance` checks a rigid pair across the interval, using a conservative displacement bound between samples. Unresolved checks fail.
- Use `cadbrief replay PARENT CANDIDATE` to check both nominal exports against the later order. Continue using `compare` for identical requirements and case grids.
- Try the [guide](examples/guide/BRIEF.md), its [successor order](examples/guide/HANDOFF.md) and the [fairing](examples/fairing/study.py). The guide includes a mechanically functional square control that fails the approved shoulder checks.

## Upgrading from 0.1

The old positional study arguments and millimetre defaults remain valid. The two new optional stages report `unassessed` when omitted. Existing millimetre runs retain `delta_mm` and `values_mm`. Runs containing degree inputs use `delta`, `values` and `units`. Readers of the stage summary should allow the new `surfaces` and `motion` entries. The comparison command normalizes absent optional fields in old plans and flags changed environments.

Study helpers imported from a study directory are removed after a run to avoid leaking new local modules to a subsequent study. Run each trusted study in its own CLI process for isolation. The SOLIDWORKS adapter remains read-only. No release status is inferred from geometric checks.
