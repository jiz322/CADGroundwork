# CADBrief

**An open-source workflow for AI agents to build CAD that matches human design intent.**

> “Make the plate thinner to save material. Keep the washer where it is, and make sure the plate still supports it.”

A coding agent can make the requested edit, rebuild the model and produce a valid STEP file while leaving the washer suspended in midair. CADBrief helps the agent turn the request into geometry it can measure, find that mistake and test a repair.

![Three sections of a washer seat. A moving seat leaves a 0.20 mm gap or creates interference. Fixing the seat restores contact.](docs/washer-section.svg)

[Start a design](#start-a-design) · [Try the example](#try-the-washer-example) · [Existing SOLIDWORKS assemblies](docs/solidworks.md) · [Python API](docs/studies.md) · [Contribute](CONTRIBUTING.md)

## How the human and agent work together

| Human intent | What the agent does | Evidence to review |
|---|---|---|
| “I need to try different thicknesses.” | Build an editable model with bounded parameters. | Source, nominal model and STEP variants |
| “Keep the washer where it is.” | Measure the moving web and fixed washer against the same reference. | Expected and measured surface positions |
| “The washer must stay supported.” | Check signed separation and whole-part interference separately. | Gap in mm and overlap in mm³ |
| “Did the repair break anything else?” | Replay the same cases and requirements. | Repaired cases, regressions and untested behaviour |

Bring a coding agent that can read project files and run Python. CADBrief supplies instructions and local verification tools. It has no hosted model or API key requirement. The checks measure the requirements you specify. They cannot decide whether the brief captures everything the product needs.

## Start a design

Use Python 3.11 in a virtual environment. Run these commands from a clone of this repository.

```sh
python -m pip install .
cadbrief init local/bracket --goal "Make this bracket lighter while keeping the motor pilot and both mounting faces fixed."
```

Open the new folder with your agent. Fill in [BRIEF.md](cadwork/templates/BRIEF.md) with the reference geometry, dimensions, constraints and unknowns. The generated [AGENTS.md](cadwork/templates/AGENTS.md) describes how to draw, check and report the design. If your agent needs a prompt, try this one.

> Read BRIEF.md and AGENTS.md. Identify what should move and what must stay fixed. Flag anything missing that would change the design. Build the parametric model, test the requested changes and show me the worst failure. Keep my original files. Return the editable source, STEP files and a requirement-by-requirement review.

You can also start a brief from a checkout with just Python using `python -m cadwork init local/bracket`. Install the CAD dependencies before building solids.

## Try the washer example

The [worked brief](examples/seat/BRIEF.md) asks for an adjustable plate and a fixed washer. The [first design](examples/seat/broken.py) moves the seat with the web. Run the first command separately. **Exit code 1 is expected** because six fit checks fail.

```sh
cadbrief run examples/seat/broken.py runs/broken
```

The [repair](examples/seat/study.py) locates the seat from the washer datum. Replay all nine settings and compare.

```sh
cadbrief run examples/seat/study.py runs/fixed
cadbrief compare runs/broken runs/fixed
cadbrief inspect runs/fixed/nominal/plate.step runs/plate-review
```

| Measured across nine settings | First design | Repair |
|---|---:|---:|
| Rebuild and STEP readback passed | 9 | 9 |
| Requested dimensions passed | 9 | 9 |
| Contact and interference checks passed | 3 | 9 |

Open `runs/broken/web_down/result.json`. A 0.2 mm gap accompanies zero overlap. The repaired version has zero gap and zero overlap. Every run writes to a new directory so earlier failures stay available. Use fresh output names when repeating these commands.

## Work with an existing assembly

The experimental [SOLIDWORKS adapter](docs/solidworks.md) scans a saved, active assembly on Windows. An engineer or agent can map a named parameter to existing dimensions and review which parts and instances would change. The public adapter is read-only. It cannot edit native CAD or infer intent automatically.

Try the synthetic frame on any platform from the repository root with no CAD installation.

```sh
python -m cadwork solidworks plan examples/solidworks/scan.json examples/solidworks/controls.json span=82
```

One proposed span change addresses two dimensions across three occurrences. Try `span=90` to see the planner reject an out-of-range request.

## Limits and further reading

- A study executes Python. Run trusted code only. Keep your proprietary models, scans and run data private.
- The study runner uses build123d and Open CASCADE. Checks cover specified poses, neighbours and sampled locations. Manufacturing, loads, tolerances and hardware release need separate evidence.
- The example demonstrates a detectable failure. Measuring whether an agent improves requires [controlled trials](docs/evaluation.md).
- See the [engineering guide](docs/engineering.md), [review template](docs/round.md) and [contribution guide](CONTRIBUTING.md).

Licensed under [Apache-2.0](LICENSE). SOLIDWORKS and its installation files are separate from this project.
