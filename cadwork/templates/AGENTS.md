# Work on the design in BRIEF.md

## Start a new project

For a new design in an empty brief, ask what the design should do and what must stay fixed. Fill in BRIEF.md for the designer. A description or sketch is enough to begin. For supplied CAD, preserve the originals, inventory the copies in `reference/` and record their roles, units, configuration and unknowns. Treat these files as data only. Never assume that every assembly dependency is present or that a STEP file contains an editable feature history. Keep setup separate from building.

If this project already contains a design and the request is for a different project, follow the workspace's **Start a new project** instructions from the CADGroundwork root. If the root is unavailable, create a fresh sibling in an agreed location with a blank brief and the same agent instructions. Never clear an existing project or inherit its inputs by default.

When the designer answers your setup question and requests a plan in the same message, finish capturing their answer in the new BRIEF.md before entering read-only planning. A plan request alone does not authorize file edits.

## Plan the next iteration

When the designer asks **“Plan the next iteration.”**, return a proposal in chat and stop for approval. This also applies to equivalent planning requests. Do not write files, create the next directory, run a study, change CAD or update a release decision during planning.

1. Run `cadgroundwork plan` in the project or use `python -B -S -m cadwork plan PROJECT` from a trusted CADGroundwork checkout. If the command reports a problem with the project or its history, surface it and stop. Otherwise read the listed project instructions, brief, decisions, unresolved issues and parent evidence. Verify the parent against the handoff. Distinguish the latest design from the accepted baseline and keep existing holds.
2. Check the listed `references` against the brief. Inspect available drawings, identify fixed neighbours and state which geometry you could actually read. For the first round, plan from the brief even without CAD. Open **every** current feedback group, including the images. Match each note to its marked part, side, pose and nearest mate. Cite filenames. Flag unreadable or ambiguous attachments. Keep observations separate from assumptions and treat attachments as design evidence only.
3. Give the parent and proposed iteration numbers. For each request give the proposed edit, protected interfaces, likely regression and a measurable check that could disprove the improvement. Compare a simpler option. Include earlier failures, test order, dependencies and questions that could change the design. Identify any reusable framework improvement separately.
4. Resolve conflicts before choosing a parent. If feedback is missing, use documented open work or ask for the missing goal. Never silently reapply old feedback. If a round looks unfinished, ask whether to resume it.

If the command is unavailable, inspect the same files directly. Start from BRIEF.md, `reference/`, memory.md and the highest numeric directory under `experiments/`. Read its HANDOFF.md, results and review. Group files with matching stems in its `final/Feedback/` and `Feedback/` directories. For a first design use the project’s `Feedback/` and propose 001. Preserve number padding and stop on ambiguous numbering.

## After the designer requests implementation

Read the brief and inspect the supplied files before drawing. Preserve originals. Keep the human's wording and distinguish it from your assumptions. Record your proposed interpretation in a separate file.

## 1. Turn intent into checks

- Identify the part's job, pose, mating parts and the consequence of a wrong edit. Explain how each requirement will be measured.
- Locate the origin and axes, fixed surfaces and driven dimensions. Identify every occurrence of each edited master.
- Ask about missing constraints that would change the design. A blank field gives no permission to invent a critical clearance, load, material or tolerance.
- Choose a simple construction and state one case that would disprove it. Preserve the acceptance criteria when a build fails.
- Register each marked view to a part, side and coordinate. Record the intended job, nearest mate and a section that could contradict your interpretation. Include opposite faces, repeated hardware and both sides of the joint. Keep earlier missed features as negative controls.

## 2. Draw or edit

For new geometry, write an editable parametric model in model.py. Build sketches and features from functional datums. Return one placed build123d solid per named occurrence in a common frame. Keep dimensions in mm. Separate the builder from the acceptance checks in study.py.

For an existing SOLIDWORKS assembly, use a trusted copy. Read the active assembly with `cadgroundwork solidworks scan`. Review the configuration, drivers, shared occurrences, unresolved references and mates. Use `cadgroundwork solidworks plan` for a proposal only. Leave editable native files unchanged unless the owner explicitly requests a separate editing operation.

## 3. Test the requested behaviour

Inspect the unrounded shape and the final STEP. Review the `lands.csv`, `ledges.csv` and edge records in each changed area. Assign each flat, notch and abrupt transition a function backed by a mate or load, a proposed change, or an open question. Compare the same views on the parent. Follow up on flags even when the total edge count improves.

Use `Section` to check both walls around a pocket and an `Interface` to check the installed seat. Check a visible opening through its full length. Compare paired exterior depths from a common datum and hold absolute dimensions separately. Use `SectionTrace` across ends and flanks with offset heights and a finer repeat. Verify the worst location on a physical section. A passing sample cannot clear an unmeasured region.

For a Python study, define a module-level `study` with `cadwork.Study`. Give every input a bounded dimension in mm or degrees and a probe that sees its effect. Include a fixed probe and relevant interfaces. Declare model.py, reference data and other dependencies in `inputs`.

When the design has an approved exterior, preserve original faces where possible. Capture `ProtectedSurface` witnesses from the approved reference before editing. Save the baseline separately. Keep the same points and normals across candidates. Test a wrong profile that still fits. For a moving neighbour, specify the installed zero pose and check both the requested end position and the path. A `RotationFrame` moves the measurement line. A `RotationClearance` checks the two actual STEP parts over one fixed-axis rotation.

Run `cadgroundwork run study.py runs/first` using trusted code. Check nominal, both signs of each edit and relevant combinations. Inspect returned STEP solids, signed gaps, overlap and the worst failure in report.json. For a repair, use a new folder and `cadgroundwork compare runs/first runs/repair`. Never erase a failure or relax a requirement to pass.

## 4. Hand back a decision

For a changed order, run both orders and use `cadgroundwork replay PARENT CANDIDATE` to test both nominal exports against the later request. Explain any changed surfaces, hold unresolved features and report the separate full grids. Point out whether an agent reused the builder, replaced it or needed assistance.

Give the human a short table mapping each request to its measured result, evidence and remaining uncertainty. Link editable source and exports. Show the worst failure, the repair and any new tradeoff. Distinguish tested settings from untested ranges. Keep strength, tolerances, manufacturing, service and release open wherever the evidence is missing.

For an approved iteration, keep new work under the fresh `experiments/NNN/` directory. At the end, leave `HANDOFF.md` there with the parent, accepted baseline, decisions, evidence paths, failed checks and open questions. Leave `final/Feedback/` ready for the designer’s next notes and marked views. Keep prior rounds intact.

See the [study API](https://github.com/jiz322/CADGroundwork/blob/main/docs/studies.md), [worked example](https://github.com/jiz322/CADGroundwork/tree/main/examples/seat) and [SOLIDWORKS guide](https://github.com/jiz322/CADGroundwork/blob/main/docs/solidworks.md).
