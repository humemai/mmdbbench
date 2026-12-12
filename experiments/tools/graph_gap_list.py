#!/usr/bin/env python3
"""The per-engine gap list of humemai/mmdbbench#272, from the landed rows of the graph lane (`results/runs_paper.csv`, lane `l2`).

For each query shape (graph OLTP: point, 1-hop, 2-hop, 3-hop-friends at each scale; graph OLAP: the LDBC-shaped analytics and LSQB Q1 to Q8 at `sf1full`) the median over
the repetitions of the p50, per engine arm, then: which engine leads, the columnar graph engine's value (LadybugDB by default, `--columnar`), and the other engines'
ratio to it. An ArcadeDB arm is its engine build (`[native]` or `[jvm]`) and, for OLAP, `+gav` or `-gav` (the Graph Analytical View on or off). A value the server stopped at its budget is censored: printed with `>` and
the ratio is a lower bound. Every number is computed here from the file; nothing is typed.

    uv run --no-project python tools/graph_gap_list.py [--csv results/runs_paper.csv] [--columnar ladybug_graph] [--markdown]

The table is for the thread of #272 only: it is the input of the per-engine gap list that is shared with each engine's maintainers before anything is published (the rule of #118).
"""

import argparse
import csv
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(os.path.dirname(HERE), "results", "runs_paper.csv")
OLTP = [
    ("point", "point_p50_ms"),
    ("1 hop", "hop1_p50_ms"),
    ("2 hops", "hop2_p50_ms"),
    ("3 hops (friends)", "hop3f_p50_ms"),
]
OLAP = [
    ("top degree", "top_degree"),
    ("same-city edges", "same_city_edges"),
    ("friend age by city", "friend_age_by_city"),
    ("degree distribution", "degree_dist"),
    ("triangles", "triangles"),
] + [(f"LSQB Q{i}", f"lsqb_q{i}") for i in range(1, 10)]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def arm(r):
    """An engine arm. ArcadeDB runs two engine builds (`engine_backend`: native or jvm) and, in the OLAP cells, with and without the Graph Analytical View (`gav`)."""
    if not r["backend"].startswith("arcadedb"):
        return r["backend"]
    return f"{r['backend']}[{r['engine_backend']}]" + ({"True": "+gav", "False": "-gav"}.get(r.get("gav"), ""))


def collect(path):
    """{(workload, scale, shape): {arm: (median_ms, censored, reps)}}"""
    rows = [r for r in csv.DictReader(open(path, newline="")) if r["lane"] == "l2" and r["rc"] == "0"]
    out = {}
    for r in rows:
        shapes = (
            [(s, c, False) for s, c in OLTP] if r["workload"] == "oltp" else [(s, c + "_p50_ms", True) for s, c in OLAP]
        )
        for shape, col, olap in shapes:
            v = num(r.get(col))
            if v is None:
                continue
            cens = olap and r.get(col.replace("_p50_ms", "_censored")) == "True"
            out.setdefault((r["workload"], r["scale"], shape), {}).setdefault(arm(r), []).append((v, cens))
    return {
        k: {a: (statistics.median(x for x, _ in vs), any(c for _, c in vs), len(vs)) for a, vs in d.items()}
        for k, d in out.items()
    }


def fmt(v, cens):
    s = f"{v:.3g}" if v < 1000 else f"{v:,.0f}"
    return (">" if cens else "") + s


def table(data, columnar):
    lines = [
        "| workload | scale | shape | leader | leader ms | %s ms | engines slower than %s (x its time) | engines faster |"
        % (columnar, columnar),
        "|---|---|---|---|---|---|---|---|",
    ]
    stats = {"leads": 0, "behind": 0, "absent": 0}
    for (wl, sc, shape), d in sorted(data.items()):
        lead = min(d, key=lambda a: d[a][0])
        if columnar not in d:
            stats["absent"] += 1
            lines.append(f"| {wl} | {sc} | {shape} | {lead} | {fmt(*d[lead][:2])} | no row | | |")
            continue
        c = d[columnar][0]
        slower = sorted(((d[a][0] / c, a, d[a][1]) for a in d if a != columnar and d[a][0] > c), reverse=True)
        faster = sorted(((c / d[a][0], a) for a in d if a != columnar and d[a][0] < c), reverse=True)
        stats["leads" if lead == columnar else "behind"] += 1
        lines.append(
            f"| {wl} | {sc} | {shape} | {lead} | {fmt(*d[lead][:2])} | {fmt(*d[columnar][:2])} | "
            + ", ".join(f"{a} {'>' if cens else ''}{x:.1f}" for x, a, cens in slower)
            + " | "
            + ", ".join(f"{a} {x:.1f}" for x, a in faster)
            + " |"
        )
    return "\n".join(lines), stats


def summary(data, columnar):
    """One line per shape: the leader, the columnar engine's time and its ratio to the leader (1.0 when it leads)."""
    lines = [
        "| workload | scale | shape | leader | leader ms | %s ms | %s / leader |" % (columnar, columnar),
        "|---|---|---|---|---|---|---|",
    ]
    for (wl, sc, shape), d in sorted(data.items()):
        lead = min(d, key=lambda a: d[a][0])
        if columnar in d:
            c = d[columnar]
            lines.append(
                f"| {wl} | {sc} | {shape} | {lead} | {fmt(*d[lead][:2])} | {fmt(*c[:2])} | {'>' if c[1] else ''}{c[0] / d[lead][0]:.1f} |"
            )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=DEFAULT_CSV)
    ap.add_argument("--columnar", default="ladybug_graph")
    ap.add_argument("--summary", action="store_true", help="the one-line-per-shape table only")
    a = ap.parse_args()
    data = collect(a.csv)
    t, st = table(data, a.columnar)
    reps = sorted({n for d in data.values() for _, _, n in d.values()})
    print(summary(data, a.columnar) if a.summary else t)
    print(
        f"\n{len(data)} shapes; {a.columnar} leads on {st['leads']}, another engine leads on {st['behind']}, no row on {st['absent']}; repetitions per cell: {reps}; the file: {os.path.relpath(a.csv)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
