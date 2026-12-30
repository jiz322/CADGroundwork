"""Export review candidates for one STEP solid. Findings require interpretation."""

import csv
from .edges import scan_solid
from .geometry import digest, reopen
from .ledges import flag, HEADER, lands, LAND_HEADER
from .runner import write
from .transitions import describe


def inspect(path, out):
    sha = digest(path)
    q = reopen(path)
    out.mkdir(parents=True)
    rows = list(scan_solid(q))
    totals, faces, corners = describe(q, rows)
    steps = list(flag(q, path.stem))
    patches = list(lands(q, rows, faces))
    headers = sorted(set().union(*(r.keys() for r in rows)))
    tables = {
        "edges": (headers, ([r.get(k, "") for k in headers] for r in rows)),
        "ledges": (HEADER, steps),
        "lands": (LAND_HEADER, patches),
        "faces": (
            "face surface area_mm2 width_index_mm analytic_radius_mm tangent_edges crease_edges paired_ids flags x y z".split(),
            faces,
        ),
        "junctions": ("vertex x y z edges".split(), corners),
    }
    for name, (header, records) in tables.items():
        with (out / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(records)
    if sha != digest(path):
        raise ValueError("STEP changed during inspection")
    info = dict(
        step_sha256=sha,
        edges=len(rows),
        candidate_ledges=len(steps),
        candidate_lands=len(patches),
        transitions=totals,
        release="hold",
    )
    write(out / "inspection.json", info)
    print(
        len(rows),
        "edges,",
        len(steps),
        "potential ledges,",
        len(patches),
        "planar patches to review,",
        totals["unresolved"],
        "unresolved edges",
    )
