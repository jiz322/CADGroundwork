# CADBrief

**An open-source workflow for AI agents to edit mechanical CAD while preserving the designer’s intent.**

> Give this roller more travel. Keep the mounting holes where they are and preserve the rounded shoulders.

A square cover can fit, move freely and still lose the feature the designer cares about. CADBrief 0.2 makes that failure measurable. An agent can turn a request into an editable model, rebuild it across a range of settings and check the resulting STEP files against the drawing.

![An underside groove extends from 32 to 51.5 degrees between fixed mounting holes. Both sections clear the roller, but only one retains the R5 and R1.25 blends.](docs/roller-guide.svg)

[Try the guide](#try-the-roller-guide) · [Start a design](#start-a-design) · [Python API](docs/studies.md) · [Surface and motion checks](docs/redesign.md) · [Release notes](CHANGELOG.md)

| Intent | Construction | Evidence after STEP exchange |
|---|---|---|
| Increase travel | Drive a round-ended channel with the requested angle and gap. | Measure the end wall in a rotating frame and check clearance over the sweep. |
| Preserve the shoulders | Cut the underside of the original curved blank. | Compare 48 points and outward normals with the approved profile. |
| Keep the mounting holes | Hold centres, bores and seats fixed. | Probe both recesses and their seat depths. |
| Change the order | Reuse the builder with new inputs. | Replay the new nominal requirements against both exports. |

Bring a coding agent that can read project files and run Python. CADBrief runs locally without a hosted model or API key. The designer selects the requirements and decides whether the result belongs on the product.

## Try the roller guide

From a clone of the repository, use Python 3.11 in a virtual environment. These examples need no SOLIDWORKS installation.

```sh
python -m pip install .
cadbrief --version
cadbrief run examples/guide/study.py runs/guide
cadbrief run examples/guide/revision.py runs/longer
cadbrief replay runs/guide runs/longer
```

[The first order](examples/guide/BRIEF.md) requests 32° of travel and 1.5 mm clearance. [The next order](examples/guide/revision.py) requests 51.5° and 1.7 mm. Both exercise nine combinations with the same builder. Open `runs/longer/nominal/cover.step` and `roller.step` together. The groove is on the underside.

`replay` checks each nominal design against the later request. The first cover interferes at 51.5°. The new channel clears the roller while keeping the same approved samples. See the [handoff measurements and limits](examples/guide/HANDOFF.md).

To see why a separate surface check matters, run the following command on its own. **Exit code 1 is expected.**

```sh
cadbrief run examples/guide/squared.py runs/square
```

```sh
cadbrief compare runs/square runs/guide
```

| First-order cases | Square control | Rounded cover |
|---|---:|---:|
| Rebuild, dimensions and fit | 9/9 | 9/9 |
| Motion clearance | 9/9 | 9/9 |
| Protected shoulders | 0/9 | 9/9 |

`compare` requires identical checks and cases. `replay` handles a changed order. Both leave hardware release on hold. Use a fresh directory for each run.

## Edit a curved profile

The [fairing](examples/fairing/study.py) turns a rise in millimetres into an asymmetric conic blend. Change the middle of the curve while holding its ends and tangent directions. [See the construction and its limits](docs/redesign.md#edit-a-blend).

```sh
cadbrief run examples/fairing/study.py runs/fairing
```

## Start a design

After installation, create a project with a brief and agent instructions.

```sh
cadbrief init local/bracket --goal "Make this bracket lighter while keeping the motor pilot and both mounting faces fixed."
```

Open the new folder with your agent. Fill in [BRIEF.md](cadwork/templates/BRIEF.md) with the reference geometry, dimensions, constraints and unknowns. The generated [AGENTS.md](cadwork/templates/AGENTS.md) describes how to draw, check and report the design. If your agent needs a prompt, try this one.

> Read BRIEF.md and AGENTS.md. Identify what should move and what must stay fixed. Flag anything missing that would change the design. Build the parametric model, test the requested changes and show me the worst failure. Keep my original files. Return the editable source, STEP files and a requirement-by-requirement review.

You can also start a brief from a checkout with just Python using `python -m cadwork init local/bracket`. Install the CAD dependencies before building solids.

## Try the washer example

![Washer sections show a gap, interference and the repaired support.](docs/washer-section.svg)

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

## Check thin walls and leftover steps

The [guide block example](docs/sections.md) rebuilds at three settings with the right base dimensions. One version leaves a thin roof, a blocked passage, mismatched tops and a lip between the probes. Run the section and profile checks to see all four failures on the exported STEP files. For a part without a study, `inspect` also lists planar patches worth reviewing in `lands.csv`.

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
- The examples demonstrate specific detectable failures. Measuring whether an agent improves requires [controlled trials](docs/evaluation.md).
- See the [engineering guide](docs/engineering.md), [review template](docs/round.md) and [contribution guide](CONTRIBUTING.md).

Licensed under [Apache-2.0](LICENSE). SOLIDWORKS and its installation files are separate from this project.
