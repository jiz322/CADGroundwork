"""Build a reviewable local source preview. No directory walks or network operations."""

from pathlib import Path
import argparse
import zipfile

ROOT = Path(__file__).resolve().parent
FILES = (
    "LICENSE",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    ".gitattributes",
    ".github/workflows/tests.yml",
    "README.md",
    "AGENTS.md",
    "incoming/README.md",
    "pyproject.toml",
    ".gitignore",
    "package_preview.py",
    "docs/engineering.md",
    "docs/projects.md",
    "docs/studies.md",
    "docs/sections.md",
    "docs/solidworks.md",
    "docs/evaluation.md",
    "docs/round.md",
    "docs/redesign.md",
    "docs/roller-guide.svg",
    "docs/washer-section.svg",
    "examples/seat/BRIEF.md",
    "examples/seat/model.py",
    "examples/seat/study.py",
    "examples/seat/broken.py",
    "examples/fairing/study.py",
    "examples/guide/BRIEF.md",
    "examples/guide/HANDOFF.md",
    "examples/guide/capture.py",
    "examples/guide/guide_model.py",
    "examples/guide/guide_study.py",
    "examples/guide/revision.py",
    "examples/guide/shoulders.json",
    "examples/guide/squared.py",
    "examples/guide/study.py",
    "examples/sections/broken.py",
    "examples/sections/fixture.py",
    "examples/sections/study.py",
    "examples/solidworks/scan.json",
    "examples/solidworks/controls.json",
    "cadwork/__init__.py",
    "cadwork/templates/AGENTS.md",
    "cadwork/templates/BRIEF.md",
    "cadwork/__main__.py",
    "cadwork/planning.py",
    "cadwork/projects.py",
    "cadwork/study.py",
    "cadwork/features.py",
    "cadwork/edges.py",
    "cadwork/transitions.py",
    "cadwork/ledges.py",
    "cadwork/geometry.py",
    "cadwork/inspection.py",
    "cadwork/runner.py",
    "cadwork/compare.py",
    "cadwork/construction.py",
    "cadwork/motion.py",
    "cadwork/replay.py",
    "cadwork/sections.py",
    "cadwork/surfaces.py",
    "cadwork/solidworks.py",
    "cadwork/sw_native.py",
    "tests/test_workbench.py",
    "tests/test_solidworks.py",
    "tests/test_cli.py",
    "tests/test_planning.py",
    "tests/test_start.py",
    "tests/test_construction.py",
    "tests/test_guide.py",
    "tests/test_motion.py",
    "tests/test_sections.py",
    "tests/test_surfaces.py",
)


def package(path):
    if path.suffix.lower() != ".zip":
        raise ValueError("Choose a new .zip file")
    sources = {}
    for name in FILES:
        p = ROOT / name
        if p.resolve(strict=True) != p or not p.is_file():
            raise ValueError(f"Expected a regular source file: {name}")
        raw = p.read_bytes()
        raw.decode("utf-8")
        sources[name] = raw
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "x") as z:
        for name, raw in sources.items():
            z.writestr(zipfile.ZipInfo(name), raw, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as z:
        if tuple(z.namelist()) != FILES or z.testzip() is not None:
            raise ValueError("Invalid archive")
    print(len(sources), "files in", path)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    package(p.parse_args().output)
