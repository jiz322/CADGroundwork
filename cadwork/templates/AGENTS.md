# Build the design in BRIEF.md

Read the brief and inspect the supplied files before drawing. Preserve originals. Keep the human's wording and distinguish it from your assumptions. Record your proposed interpretation in a separate file.

## 1. Turn intent into checks

- Identify the part's job, pose, mating parts and the consequence of a wrong edit. Explain how each requirement will be measured.
- Locate the origin and axes, fixed surfaces and driven dimensions. Identify every occurrence of each edited master.
- Ask about missing constraints that would change the design. A blank field gives no permission to invent a critical clearance, load, material or tolerance.
- Choose a simple construction and state one case that would disprove it. Preserve the acceptance criteria when a build fails.

## 2. Draw or edit

For new geometry, write an editable parametric model in model.py. Build sketches and features from functional datums. Return one placed build123d solid per named occurrence in a common frame. Keep dimensions in mm. Separate the builder from the acceptance checks in study.py.

For an existing SOLIDWORKS assembly, use a trusted copy. Read the active assembly with `cadbrief solidworks scan`. Review the configuration, drivers, shared occurrences, unresolved references and mates. Use `cadbrief solidworks plan` for a proposal only. Leave editable native files unchanged unless the owner explicitly requests a separate editing operation.

## 3. Test the requested behaviour

For a Python study, define a module-level `study` with `cadwork.Study`. Give every input a bounded dimension and a probe that sees its effect. Include a fixed probe and relevant interfaces. Declare model.py and other dependencies in `inputs`.

Run `cadbrief run study.py runs/first` using trusted code. Check nominal, both signs of each edit and relevant combinations. Inspect returned STEP solids, signed gaps, overlap and the worst failure in report.json. For a repair, use a new folder and `cadbrief compare runs/first runs/repair`. Never erase a failure or relax a requirement to pass.

## 4. Hand back a decision

Give the human a short table mapping each request to its measured result, evidence and remaining uncertainty. Link editable source and exports. Show the worst failure, the repair and any new tradeoff. Distinguish tested settings from untested ranges. Keep strength, tolerances, manufacturing, service and release open wherever the evidence is missing.

See the [study API](https://github.com/jiz322/cadbrief/blob/main/docs/studies.md), [worked example](https://github.com/jiz322/cadbrief/tree/main/examples/seat) and [SOLIDWORKS guide](https://github.com/jiz322/cadbrief/blob/main/docs/solidworks.md).
