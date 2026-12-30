# Parameterize an existing assembly

Start with one task, such as changing the span of a frame. Keep SOLIDWORKS as the source of geometry. Put the accepted parameter names, limits and dimension mappings in a separate JSON file. An agent can read that file and propose changes without access to the CAD session.

## Try a proposal offline

From the project root, use Python 3.11 or later. This part uses only the standard library.

```powershell
python -B -m cadwork solidworks plan examples/solidworks/scan.json examples/solidworks/controls.json span=82
python -B -m cadwork solidworks plan examples/solidworks/scan.json examples/solidworks/controls.json span=90
```

The [synthetic scan](../examples/solidworks/scan.json) contains invented names, hashes and placements. The [controls](../examples/solidworks/controls.json) link the two source dimensions to one span. At 82 mm, the rail dimension changes once for both installed rails. The panel has its own dimension. At 90 mm, the proposal is rejected because the reviewed input range ends at 85 mm. Try removing one rail from the occurrence list in a copy of the controls. That should fail as well.

## Scan an open project on Windows

1. Install the optional dependency with `python -m pip install ".[solidworks]"`. A working SOLIDWORKS desktop installation is required for this step. The adapter was exercised with SOLIDWORKS 2026 SP0.
2. Use a trusted, self-contained copy with the referenced files under its root directory. Open the saved top-level assembly, activate the intended configuration and finish any edits before scanning. Keep the session idle until the scan completes.
3. Substitute the active assembly path and choose a fresh output file.

```powershell
cadgroundwork solidworks scan local/frame/frame.sldasm runs/frame/scan.json
```

The adapter connects to a running instance. If more than one is available, select the correct process with `--pid NUMBER`. It checks the active document path. It never opens, resolves, changes configurations, rebuilds or saves CAD. The scan file can reveal design information, including filenames, sizes, component names and diagnostics. Keep real scans and controls private.

The scan groups parts by referenced document and configuration. It records installed occurrences, native transforms, file hashes, available display dimensions, the direct members of mate groups and reasons for skipping an edit. Inspect `unresolved`, `dirty` and `blockers`. The transform array uses SOLIDWORKS conventions with translations in metres. Dimension units are explicit. The scan covers only the active assembly configuration. Component identities and transforms are observations in this snapshot. Mate references are local to the owning assembly.

## Review the controls

Copy the example controls into the private project. Use the printed `scan_sha256`, which fingerprints the parsed scan in canonical key order. Choose an engineering name. Set an absolute nominal and limits in millimetres. For each target, copy the exact file, configuration, dimension name and complete list of occurrence names from the scan. A control can drive several dimensions to the same absolute value. Keep a single owner for each dimension. Bounds are proposed input restrictions, with no assertion of functional fit.

Run `plan` with the new paths and one or more `name=mm` arguments. It validates the complete map and prints only the requested groups. The offline command checks the supplied snapshot. It cannot detect edits made to a live model since the snapshot. Rescan before acting and review changed evidence before updating a fingerprint.

- An unresolved, virtual, suppressed, lightweight or out-of-directory reference prevents planning. A dirty or rebuild-pending model also stops the plan.
- This version excludes owners with multiple configurations, design tables, equations, declared external dependencies or view-only status. It declines read-only, driven, reference, non-length and ambiguous dimensions. Assembly-level inputs and mate edits are outside the first version.
- Display dimensions do not describe every feature or dependency. Imported solids may have no usable inputs. Repeated lengths alone cannot establish a relationship. Uses in other assemblies, undocumented links and design intent still require review.

## Verify a proposed change

A proposal carries no CAD write permission. Record the nominal geometry and any existing faults first. On an isolated copy, perturb one candidate at a time and measure the affected surfaces in assembly coordinates. Then test both signs and combined edits. Check native rebuild and value readback, installed STEP geometry, fixed datums, signed gaps, support and overlap separately. See the [engineering guide](engineering.md) and [study API](studies.md). A future native executor should recheck every reference and proposed value in a disposable workspace, retain failed cases and return evidence before any promotion.

The reference points for the scanner are the SOLIDWORKS API descriptions of [component traversal](https://help.solidworks.com/2026/English/api/sldworksapi/SOLIDWORKS.Interop.sldworks~SOLIDWORKS.Interop.sldworks.IComponent2~GetChildren.html), [referenced configurations](https://help.solidworks.com/2026/english/api/sldworksapi/SolidWorks.Interop.sldworks~SolidWorks.Interop.sldworks.IComponent2~ReferencedConfiguration.html), [display dimension traversal](https://help.solidworks.com/2026/English/api/sldworksapi/SolidWorks.Interop.sldworks~SolidWorks.Interop.sldworks.IFeature~GetNextDisplayDimension.html) and [dimension types](https://help.solidworks.com/2026/english/api/swconst/SolidWorks.Interop.swconst~SolidWorks.Interop.swconst.swDimensionParamType_e.html).
