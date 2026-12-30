# Contributing to CADGroundwork

A useful contribution starts with a small design request an agent can get wrong. Describe the failure in mechanical terms, show how a reviewer could measure it and make the example reproducible without your own CAD files.

## Local checks

Use Python 3.11 in a virtual environment from the repository root.

```sh
python -m pip install -e .
python -B -m unittest discover -s tests -v
python -B package_preview.py dist/source.zip
```

Use a fresh archive filename for a repeat run. The tests include the intentionally flawed plate, the repair and a comparison with an altered requirement that must be rejected. Windows users can install `".[solidworks]"` to exercise the optional COM adapter. CI exercises the planner without a native CAD session.

## Pull requests

- Keep the human request, what may change, what must be held fixed and what would disprove the proposed improvement together.
- Include a portable counterexample and test. Preserve the failed edit and the matching repaired case. For AI workflow changes include the prompt, inputs, intervention history and what remains unverified.
- Use synthetic fixtures. Keep real files, assembly scans, private paths, credentials and run directories out of the repository. Review your staged diff before pushing. Add intended source files to the explicit list in `package_preview.py`.
- Only contribute material you have permission to share under Apache-2.0. Identify third-party material and its terms. Never upload proprietary CAD, vendor libraries or credentials to an issue.

For changes to geometry or inspection run the [roller guide](examples/guide/BRIEF.md) and its [second order](examples/guide/HANDOFF.md). Keep `shoulders.json` independent of candidate edits. A changed baseline requires a separate drawing review. Include the counterexample alongside a new check.

Python studies execute local code with the current user's permissions. Review unfamiliar studies and their imports before running them. Treat archived reports and STEP models as untrusted inputs.
