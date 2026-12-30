# Working in CADGroundwork

Read README.md and docs/engineering.md. For a new design, start from the human's brief and follow cadwork/templates/AGENTS.md. Use a separate folder under local/ for real projects. Keep the reusable package and tests free of private project names, dimensions, file paths and vendor geometry.

## Conduct a study

- State the engineering prediction, simpler option, disproof case, fixed frame, named neighbour and worst plausible loss before editing. Use docs/round.md.
- Preserve the original and the previous accepted inputs. Never build into a reference directory. Each run uses a fresh output directory. Keep failed cases and their original signs.
- Put drawing-specific coordinates, parameter bounds, construction and release criteria in the application. Move a technique into cadwork only if it has a portable example and a test that fails when the technique is wrong.
- Test native geometry, STEP readback, intended motion, control surfaces and fit separately. Keep the mating part and support condition visible. Identify which observations are sampled. Do not relax a requirement to pass a failing edit.
- For a design decision, give the independent reviewer the original question, controls, files and the risk to challenge. Preserve their independent measurement and disagreements. If unavailable, mark the review incomplete.
- Keep the engineering outcome separate from the workflow outcome. Record setup time, failed attempts, interventions, errors missed and any version changes. A successful run cannot authorize hardware.

## Maintain the project

Run `python -B -m unittest discover -s tests -v` after framework changes. Check the intentionally broken example and the repair. Never include local applications, raw CAD exports, run artifacts or private history in the portable preview. The packaging command creates a local artifact only.
