"""Create a private design workspace without loading a CAD kernel."""

from importlib.resources import files
import os
from pathlib import Path, PureWindowsPath
import re
from shutil import copyfile
from tempfile import TemporaryDirectory


# Copy and index these as data. File recognition does not imply a native reader.
REFERENCE_TYPES = frozenset(
    ".step .stp .iges .igs .brep .x_t .x_b .sat .sldprt .sldasm .slddrw "
    ".fcstd .f3d .f3z .ipt .iam .prt .asm .catpart .catproduct .3dm "
    ".dxf .dwg .stl .obj .3mf .ply .glb .gltf "
    ".pdf .png .jpg .jpeg .webp .tif .tiff .bmp .svg".split()
)


def create_project(folder, goal=None):
    """Write the project templates only in a fresh directory."""
    if goal is not None and not goal.strip():
        raise ValueError("Give the goal in one or more sentences")
    templates = files("cadwork").joinpath("templates")
    folder.mkdir(parents=True)
    for name in ("AGENTS.md", "BRIEF.md"):
        text = templates.joinpath(name).read_text(encoding="utf-8")
        if name == "BRIEF.md" and goal is not None:
            text = text.replace(
                "[Describe the job this design must do.]", goal.strip(), 1
            )
        with (folder / name).open("x", encoding="utf-8") as stream:
            stream.write(text)
    (folder / "Feedback").mkdir()
    (folder / "reference").mkdir()


def reference_files(path):
    """Walk just a selected reference tree, rejecting links and special files."""
    if path.resolve(strict=True) != path:
        raise ValueError(
            f"Provide original files instead of a linked reference: {path}"
        )
    if path.is_dir():
        for child in sorted(path.iterdir()):
            if not child.name.startswith((".", "~$")):
                yield from reference_files(child)
    elif path.is_file() and path.suffix.lower() in REFERENCE_TYPES:
        yield path


def _sources(inputs):
    copies = {}
    for item in inputs:
        source = Path(os.path.abspath(item))
        found = False
        for file in reference_files(source):
            relative = file.relative_to(source.parent)
            key = relative.as_posix().casefold()
            if key in copies:
                raise ValueError(f"Two references would use the same name: {relative}")
            copies[key] = file, relative
            found = True
        if not found:
            raise ValueError(f"No supported CAD files, drawings or images in {source}")
    return copies.values()


def _project_name(local, name):
    if name is None:
        number = 1
        while os.path.lexists(local / f"project-{number:03d}"):
            number += 1
        return f"project-{number:03d}"
    if (
        not name.strip()
        or name != name.strip()
        or name.startswith(".")
        or name.endswith(".")
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        or PureWindowsPath(name).is_reserved()
        or name.casefold() == "active.txt"
    ):
        raise ValueError("Use a single project name, without a path")
    return name


def start_project(workspace, name=None, goal=None, references=()):
    """Prepare all files before switching the workspace to this new project."""
    root = workspace.resolve(strict=True)
    local = root / "local"
    active = local / "active.txt"
    if local.resolve() != local or active.resolve() != active:
        raise ValueError("Use a regular local directory and project selector")
    target = local / _project_name(local, name)
    if os.path.lexists(target):
        raise ValueError(f"Project already exists: {target}")
    if active.exists() and not active.is_file():
        raise ValueError(f"Expected a file at {active}")
    sources = _sources(references)
    local.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=local) as staging:
        draft = Path(staging) / "project"
        create_project(draft, goal)
        paths = []
        for source, relative in sources:
            dest = draft / "reference" / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            copyfile(source, dest)
            paths.append(dest.relative_to(draft).as_posix())
        selector = Path(staging) / "active.txt"
        selector.write_text(
            target.relative_to(root).as_posix() + "\n", encoding="utf-8"
        )
        draft.rename(target)
        selector.replace(active)
    return {"project": str(target), "references": sorted(paths)}
