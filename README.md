# CADGroundwork

**Start with an idea or an existing part. Keep the reasoning behind each revision.**

CADGroundwork is an open-source Python framework that keeps the designer’s brief, an editable parametric CAD model, and executable checks in one codebase. The next agent can see what to change, what must stay fixed, and how to test the result.

[Start a design](#start-a-design) · [Plan the next iteration](#plan-the-next-iteration) · [Try the roller guide](#try-the-roller-guide) · [Python API](docs/studies.md) · [Release notes](CHANGELOG.md)

## Start a design

1. [Download the source folder](https://github.com/jiz322/CADGroundwork/releases/download/v0.4.0/CADGroundwork-0.4.0-source.zip) and unzip it, or use a clone. Open the **CADGroundwork folder** in Codex or another coding agent that reads [AGENTS.md](AGENTS.md) and can edit local files.
2. If you have CAD, put copies in [incoming/](incoming/) with assembly subfolders intact, attach them in chat or point the agent to their location. For a new design, skip this step.
3. Say **“Start a new project.”**

The agent creates and selects a fresh folder under `local/`, asks what the design should do and writes the brief for you. No terminal commands, CAD installation or form filling are needed for setup or planning.

| Starting point | What you might tell the agent when it asks |
|---|---|
| An idea | “Design a sensor bracket with 20 mm of vertical travel. The two mounting holes must stay 40 mm apart.” |
| An existing assembly | “Make the plate thinner. Keep the washer in its installed position and fully supported.” |

The agent keeps the original files in place and copies selected CAD, drawings and images into the project's `reference/` folder. It records known constraints and flags missing information. Copying a native assembly does not establish that its dependencies are complete. A STEP file alone cannot recover the original feature history. Read the [project guide](docs/projects.md) for supported inputs, privacy and how to switch projects.

## Plan the next iteration

In the same workspace, say **“Plan the next iteration.”**

The agent reads the brief, reference inventory, prior decisions and latest feedback. It proposes changes, risks and a test for each request in chat, then waits for approval. The first plan is 001. Review it before asking the agent to build anything. Geometry checks require the [Python CAD dependencies](#try-the-roller-guide).

After a build, leave notes or marked views in the completed round's `final/Feedback/` folder. Pair a screenshot and its note by name, for example `2-seat.png` and `2-seat.txt`. Ask the same question to plan the following round.

## What changes on the second iteration?

> Give this roller more travel. Keep the mounting holes where they are and preserve the rounded shoulders.

The [original brief](examples/guide/BRIEF.md) calls for 32° of travel and 1.5 mm of clearance. The [revision](examples/guide/revision.py) increases travel to 51.5° and clearance to 1.7 mm. Only the inputs change. Both versions use the same [parametric model](examples/guide/guide_model.py), [checks](examples/guide/guide_study.py), and [48 reference points and normals](examples/guide/shoulders.json) on the rounded shoulders.

![An underside groove extends from 32 to 51.5 degrees between fixed mounting holes. Both sections clear the roller, but only one retains the R5 and R1.25 blends.](docs/roller-guide.svg)

At 51.5°, the roller strikes the original cover. The revised channel clears it. A [square-edged cover](examples/guide/squared.py) shows why the model needs independent checks. It passes all nine fit and motion tests for the original brief, yet fails every shoulder check.

| Intent | Construction | Evidence after STEP exchange |
|---|---|---|
| Increase travel | Drive a round-ended channel with the requested angle and gap. | Measure the end wall in a rotating frame and check clearance over the sweep. |
| Preserve the shoulders | Cut the underside of the original curved blank. | Compare 48 points and outward normals with the approved profile. |
| Keep the mounting holes | Hold centres, bores and seats fixed. | Probe both recesses and their seat depths. |
| Review the revision | Reuse the model with new inputs. | Test both exports against the revised requirements. |

Use any coding agent that can read project files and run Python. CADGroundwork itself runs locally without a hosted model or API key. The designer sets the requirements and reviews the results.

## Try the roller guide

The [v0.3.0 release](https://github.com/jiz322/CADGroundwork/releases/tag/v0.3.0) includes worked examples you can open in a STEP viewer. To rebuild them, use the source archive or a clone of this repository and a Python 3.11 virtual environment. These examples need no SOLIDWORKS installation.

```sh
python -m pip install .
cadgroundwork --version
cadgroundwork run examples/guide/study.py runs/guide
cadgroundwork run examples/guide/revision.py runs/longer
cadgroundwork replay runs/guide runs/longer
```

Each run tests nine combinations of travel and clearance. Open `runs/longer/nominal/cover.step` and `roller.step` together to see the groove on the underside.

`replay` checks both nominal STEP exports against the revised brief. The [handoff](examples/guide/HANDOFF.md) records the measurements, failed attempts, and questions that still need human review.

To see why a separate surface check matters, run the following command on its own. **Exit code 1 is expected.**

```sh
cadgroundwork run examples/guide/squared.py runs/square
```

```sh
cadgroundwork compare runs/square runs/guide
```

| First-order cases | Square control | Rounded cover |
|---|---:|---:|
| Rebuild, dimensions and fit | 9/9 | 9/9 |
| Motion clearance | 9/9 | 9/9 |
| Protected shoulders | 0/9 | 9/9 |

`compare` requires identical checks and cases. Use `replay` when the requirements change. Both leave hardware release on hold. Use a fresh directory for each run.

If you used CADBrief, the Python distribution is still `cadbrief` and the imports remain `cadwork`. After installation, `cadgroundwork` and `cadbrief` run the same commands.

## Edit a curved profile

The [fairing](examples/fairing/study.py) turns a rise in millimetres into an asymmetric conic blend. Change the middle of the curve while holding its ends and tangent directions. [See the construction and its limits](docs/redesign.md#edit-a-blend).

```sh
cadgroundwork run examples/fairing/study.py runs/fairing
```

## Try the washer example

![Washer sections show a gap, interference and the repaired support.](docs/washer-section.svg)

The [worked brief](examples/seat/BRIEF.md) asks for an adjustable plate and a fixed washer. The [first design](examples/seat/broken.py) moves the seat with the web. Run the first command separately. **Exit code 1 is expected** because six fit checks fail.

```sh
cadgroundwork run examples/seat/broken.py runs/broken
```

The [repair](examples/seat/study.py) locates the seat from the washer datum. Replay all nine settings and compare.

```sh
cadgroundwork run examples/seat/study.py runs/fixed
cadgroundwork compare runs/broken runs/fixed
cadgroundwork inspect runs/fixed/nominal/plate.step runs/plate-review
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
