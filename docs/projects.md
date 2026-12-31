# Starting and continuing a project

Open the folder containing the root AGENTS.md in a coding agent with local read and write access. If your agent does not load instructions automatically, ask it to follow that file. Setup and planning use the local project files. The agent itself may have its own account or network requirements.

## Start a new project

Say **“Start a new project.”** A name and a model are optional. The agent can begin with a sketch, a description or a set of CAD files. It captures your answers in BRIEF.md. Identify what may move, what must stay fixed and the most expensive failure to avoid. Leave unknowns open until you have evidence.

Each new project gets a fresh directory under `local/`. Starting another changes the selection and keeps the earlier design intact. To return to one, tell the agent which project to use, for example “Switch back to the bracket and plan the next iteration.” The agent can select it by saving the relative project path in `local/active.txt`.

## Bring an existing design

- Choose individual files or a folder containing just the relevant design. For a native assembly, include referenced parts and subassemblies and preserve their directory layout. Name the top-level model, configuration, units and fixed neighbours when known.
- Start with copies in `incoming/` or give the agent their paths. Move old drop copies out of that folder before starting an unrelated project. To add more references later, ask the agent to place copies in the same project's `reference/` folder. The next plan discovers them automatically.
- The setup helper copies supported design files, preserving the selected folder's name and subdirectories. It skips unrelated file types, hidden entries and temporary lock files. It refuses linked references and conflicting file names. Check the copied list, especially when a native model uses external references. Never use an import as a backup of a complete assembly.
- The [file list](../cadwork/projects.py) includes STEP, IGES, SOLIDWORKS, FreeCAD, DXF, STL, PDF and common images. These are formats the helper can **collect**. For geometry, CADGroundwork can inspect a single STEP solid and offers a [read-only SOLIDWORKS assembly adapter](solidworks.md). Ask for a neutral export or marked drawing if your agent cannot read a source file.
- Git ignores projects under `local/` and drop files under `incoming/` in this checkout. Keep sensitive files in an approved location. Check your agent's data handling settings before sharing a private design. Never execute untrusted project code.

## Continue a design

The agent keeps the current brief separate from numbered rounds. After implementing an approved change it records the decisions, failures, evidence and accepted baseline in the round's handoff. The next plan uses the latest design even if hardware approval is on hold.

```text
bracket/
  reference/
  Feedback/
  AGENTS.md
  BRIEF.md
  experiments/009/
    HANDOFF.md
    final/Feedback/
      1-tool-access.jpg
      2-seat.png
      2-seat.txt
```

Here the agent proposes **010**. The image without a note still counts. The handoff should identify the accepted baseline, decisions, evidence and unresolved failures. A completed review can still leave hardware on hold.

## How the agent finds the work

`cadgroundwork plan` prints a read-only JSON index. The agent uses it to open the evidence and write the proposal. The command needs no CAD installation, executes no study and creates no iteration. From a checkout you can inspect the index with `python -B -S -m cadwork plan local/bracket`.

- The highest numbered directory in `experiments/` supplies the parent. With no rounds, planning starts at 001. Duplicate numbers, an explicitly incomplete review or a newest round lacking a handoff, results, completed review or feedback require clarification.
- Only the parent’s `final/Feedback/` and `Feedback/` supply new requests. With no current feedback, the agent uses the brief and open issues. It keeps older requests in their original context.
- For an **existing project**, keep its instructions and add the [planning section](../cadwork/templates/AGENTS.md#plan-the-next-iteration) once. Point `cadgroundwork plan PROJECT` to its folder. A project can have `objective.md` or `experiments/` instead of a brief.
- From a workspace, the command can select the sole project under `local/`. To choose a default, put a single project path in `local/active.txt`, relative to the workspace or absolute. This checkout ignores `local/`, so the selection stays private. An explicit project path works independently of the workspace default.

## Optional commands for automation

The agent handles these steps for a designer. To reproduce the workflow in a fresh checkout with Python 3.11 or newer, run the following from the repository root.

```sh
python -B -S -m cadwork start bracket --goal "Keep both mounting holes fixed."
python -B -S -m cadwork plan
```

With inputs, add `--reference incoming` to the first command, or pass `--reference` once per file. Without a name, `start` selects a free name such as `project-001`. After installation the equivalent command is `cadgroundwork start`. Use `cadgroundwork init PATH` to create a standalone project without changing the active selection.

## What we tried

Two fresh agent sessions received only “Start a new project” in separate source folders. One folder had no design files. The other contained the public washer example's plate and washer STEP files in `incoming/`. Both created a new project and asked for the design goal. The designer then supplied the bracket or washer request from the [quick start](../README.md#start-a-design) and asked for the next plan.

In the first washer trial, the agent planned the change but left the goal out of the brief. We clarified the order of those steps in the instructions and repeated the trial from a fresh folder. The agent saved the goal before proposing 001. These trials check the workflow with a particular agent. They do not establish engineering correctness or performance across agents.
