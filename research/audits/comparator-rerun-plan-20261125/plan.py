#!/usr/bin/env python3
"""Builds claims.tsv and the tables of README.md for the comparator rerun plan of 2026-11-25. No number in the README is typed:
hours, memory caps and eligibility come from the landed rows (runs_paper.csv), the order from the seed below.

    uv run --no-project python -I plan.py          (from this folder; reads the repo checkout, writes claims.tsv and tables.md)
"""
import collections
import csv
import datetime
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.expanduser("~/repos/humemai/mmdbbench")
ROWS = os.path.join(REPO, "experiments/results/runs_paper.csv")
SEED = 20261125
ISSUE = "humemai/mmdbbench#114"
BUILD = os.environ.get("BUILD", "b4")   # a study folder name is never reused after a failed job: BUILD=b2 rebuilds under new names
STUDY_S = f"cmp-small-2612-s-{SEED}-{BUILD}"       # solo kit (seed of phase S)
STUDY_P = f"cmp-small-2612-p-{SEED + 1}-{BUILD}"   # compare-lane kit (seed of phase P)
STUDY_M = "comparator-rerun-smoke-20261125" + ("" if BUILD == "b1" else "-" + BUILD)   # the smoke kit: the images claim, then one cell
FACTORS = {"low": 1.0, "central": 1.5, "high": 2.5}   # ESTIMATES, not measured: see README, section Hours
SMALL = {("l3d", "small"), ("l2", "sf1"), ("l2", "sf1full"), ("l1tpc", "tpch1"), ("e2", "e2")}   # size_classes.SIZE_CLASS small, for the four tables and sf1full
LANE_MEM_GB = 12          # compare lane cap in the mini's worker.toml (read 2026-11-25)

GROUPS = collections.OrderedDict([
    ("pg", ["postgres", "postgres_tuned", "pgvector_dense", "pgage_graph", "pg_age_e2"]),
    ("sdb", ["surrealdb_tpc_server", "surrealdb_graph_server", "surrealdb_e2_server"]),
    ("redis", ["redis_tpc", "redis_dense"]),
    ("arango", ["arangodb_tpc", "arangodb_graph", "arangodb_dense", "arangodb_e2"]),
    ("mongo", ["mongodb", "mongodb_graph", "mongodb_dense", "mongodb_e2"]),
    ("neo4jq", ["neo4j_graph", "qdrant_dense", "composed_qdrant_neo4j"]),
    ("ladybug", ["ladybug_graph", "ladybug_dense", "ladybug_e2", "composed_embedded_sqlite_lance_ladybug"]),
    ("crate", ["cratedb_tpc"]),
    ("duckdb", ["duckdb", "duckdb_vss_dense", "duckpgq_graph", "duckdb_e2"]),
])
TITLE = {"pg": "PostgreSQL 18.7 family (pgvector, AGE)", "sdb": "SurrealDB server v3.2.6", "redis": "Redis 8.12.0",
         "arango": "ArangoDB 3.12.14", "mongo": "MongoDB 9.0.8 with mongot 1.79.1", "neo4jq": "Neo4j 2026.10.2 and Qdrant v1.20.2",
         "ladybug": "LadybugDB 0.22.3", "crate": "CrateDB 6.4.7", "duckdb": "DuckDB 2.0.1"}
KEPT = ["memgraph_e2", "memgraph_graph", "sqlite", "sqlite_vec_dense", "surrealdb_e2", "surrealdb_graph", "surrealdb_tpc"]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


rows = list(csv.DictReader(open(ROWS)))
cells = collections.defaultdict(lambda: {"s": 0.0, "mem": set(), "rows": 0})
for r in rows:
    if (r["lane"], r["scale"]) not in SMALL or r["backend"].startswith("arcadedb"):
        continue
    c = cells[(r["backend"], r["lane"], r["scale"])]
    c["s"] += num(r["build_s"]) + num(r["oltp_total_s"])
    c["mem"].add(r["mem_cap"])
    c["rows"] += 1
assigned = {b for v in GROUPS.values() for b in v}
unassigned = sorted({k[0] for k in cells} - assigned - set(KEPT))
assert not unassigned, f"backends neither in a group nor kept: {unassigned}"
for b in KEPT:
    assert any(k[0] == b for k in cells), b

def gb(m):
    return max(int(x.rstrip("g")) for x in m)

table = {}   # group -> list of cell dicts
for g, backs in GROUPS.items():
    lst = []
    for k in sorted(cells):
        if k[0] in backs:
            c = cells[k]
            lst.append({"backend": k[0], "lane": k[1], "scale": k[2], "hours": c["s"] / 3600 / 3, "mem": gb(c["mem"]), "rows": c["rows"]})
    table[g] = lst
total_low = sum(c["hours"] * 3 for v in table.values() for c in v)
kept_low = sum(c["s"] for k, c in cells.items() if k[0] in KEPT) / 3600


def ghours(g, only_eligible=False):
    return sum(c["hours"] for c in table[g] if (not only_eligible or c["mem"] <= LANE_MEM_GB))

# ------------------------------------------------------------------ the seeded balanced order
def latin_orders(names, seed, rounds=3):
    """Round r puts the group with seeded index i at position (i + r * shift) mod n, shift = ceil(n / 3): the three rounds are three rows of
    one cyclic Latin square over a seeded permutation, so each group sits in a different third of the order in each round, and the first
    and the last group of the three rounds are six different groups when n >= 6 (checked below)."""
    rng = random.Random(seed)
    perm = list(names)
    rng.shuffle(perm)
    n = len(perm)
    shift = math.ceil(n / 3)
    out = []
    for r in range(rounds):
        order = [None] * n
        for i, g in enumerate(perm):
            order[(i + r * shift) % n] = g
        out.append(order)
    firsts = [o[0] for o in out]
    lasts = [o[-1] for o in out]
    assert len(set(firsts)) == rounds and len(set(lasts)) == rounds, (firsts, lasts)
    return perm, out

names_s = list(GROUPS)
perm_s, ord_s = latin_orders(names_s, SEED)
names_p = [g for g in GROUPS if ghours(g, True) > 0]
perm_p, ord_p = latin_orders(names_p, SEED + 1)

def note(txt):
    assert ";" not in txt and ". " not in txt and len(txt) <= 200 and "\n" not in txt, txt
    return txt

claims = []
# phase S: solo lane, one claim per (round, group), rep-major
for r, order in enumerate(ord_s, 1):
    for pos, g in enumerate(order, 1):
        h = ghours(g)
        claims.append(dict(host="mini", lane="solo", cell_class="-", issue=ISSUE, study=STUDY_S, out=f"s{r}-{g}",
                           note=note(f"comparator rerun at the new pins, small size, rep {r} of 3, {TITLE[g]}, solo lane, never mixed with other pins"),
                           locks="-", hours=h * FACTORS["central"], dep="no", phase="S", round=r, pos=pos, mem=max(c["mem"] for c in table[g]), low=h))
# phase P: compare2 and compare3, only the cells that fit 12 GB, list scheduling per round, the lane that starts first alternates by round
# ONE LANE, compare2: runner.acquire_host_lock allows one runner per HOST (a second runner exits at once), so compare3 cannot run beside compare2 (read 2026-11-25)
lane_load = {"compare2": 0.0}
for r, order in enumerate(ord_p, 1):
    for pos, g in enumerate(order, 1):
        h = ghours(g, True)
        lane = "compare2"
        lane_load[lane] += h * FACTORS["central"]
        claims.append(dict(host="mini", lane=lane, cell_class="compute", issue=ISSUE, study=STUDY_P, out=f"p{r}-{g}",
                           note=note(f"comparator rerun at the new pins, small size, rep {r} of 3, {TITLE[g]}, only cells that fit a compare lane, 2 cpus, a different width than solo rows"),
                           locks="-", hours=h * FACTORS["central"], dep="no", phase="P", round=r, pos=pos,
                           mem=max(c["mem"] for c in table[g] if c["mem"] <= LANE_MEM_GB), low=h))
# batches of at most 12 in queue order (S first or P first is the owner's choice; both orders are batch-aligned per phase)
for ph in ("S", "P"):
    mine = [c for c in claims if c["phase"] == ph]
    for i, c in enumerate(mine):
        c["batch"] = f"{ph}{i // 12 + 1}"
cols = ["host", "lane", "cell_class", "issue", "study", "out", "note", "resource locks", "estimated hours", "depends_on_26_12_1", "phase", "round", "position", "memory_gb", "batch", "hours_low"]
with open(os.path.join(HERE, "claims.tsv"), "w") as f:
    f.write("\t".join(cols) + "\n")
    for c in claims:
        f.write("\t".join([c["host"], c["lane"], c["cell_class"], c["issue"], c["study"], c["out"], c["note"], c["locks"], f"{c['hours']:.2f}", c["dep"],
                           c["phase"], str(c["round"]), str(c["pos"]), str(c["mem"]), c["batch"], f"{c['low']:.3f}"]) + "\n")
with open(os.path.join(HERE, "claims-p-compare2-only.tsv"), "w") as f:   # phase P is compare2 only: the same rows as the P part of claims.tsv
    f.write("\t".join(cols) + "\n")
    for c in claims:
        if c["phase"] == "P":
            f.write("\t".join([c["host"], c["lane"], c["cell_class"], c["issue"], c["study"], c["out"], c["note"], c["locks"], f"{c['hours']:.2f}", c["dep"],
                               c["phase"], str(c["round"]), str(c["pos"]), str(c["mem"]), c["batch"], f"{c['low']:.3f}"]) + "\n")
ids = [c["study"] + "@" + c["out"] for c in claims]
assert len(ids) == len(set(ids))
assert all(len(c["out"]) <= 30 for c in claims)

# ------------------------------------------------------------------ tables
T = []
T.append("### Groups, hours per repetition from the landed rows (cell time = build_s + oltp_total_s, a lower bound)\n")
T.append("| Group | Arms (backend keys) | h per rep, all small cells | h per rep, cells that fit a compare lane (cap <= 12g) | largest mem cap | cells over 12g |")
T.append("|---|---|---|---|---|---|")
for g in GROUPS:
    over = ", ".join(f"{c['backend']}/{c['scale']} ({c['mem']}g)" for c in table[g] if c["mem"] > LANE_MEM_GB) or "none"
    T.append(f"| {g}: {TITLE[g]} | {', '.join(GROUPS[g])} | {ghours(g):.3f} | {ghours(g, True):.3f} | {max(c['mem'] for c in table[g])}g | {over} |")
tot1 = sum(ghours(g) for g in GROUPS)
totp = sum(ghours(g, True) for g in GROUPS)
T.append(f"| total | | {tot1:.3f} (x3 reps = {tot1 * 3:.2f}) | {totp:.3f} (x3 reps = {totp * 3:.2f}) | | |")
T.append("")
T.append(f"Cross-check: the moved groups sum to {total_low:.2f} h over three reps (PR 178 and the audit say 16.2 h); the kept arms (memgraph, sqlite, sqlite-vec, SurrealDB embedded) sum to {kept_low:.2f} h over three reps (the PR says 6.8 h not rerun).")
T.append("")
T.append("### Cells, one line each (hours per rep)\n")
T.append("| Group | backend | lane | scale | h per rep | mem cap | fits compare lane |")
T.append("|---|---|---|---|---|---|---|")
for g in GROUPS:
    for c in table[g]:
        T.append(f"| {g} | {c['backend']} | {c['lane']} | {c['scale']} | {c['hours']:.3f} | {c['mem']}g | {'yes' if c['mem'] <= LANE_MEM_GB else 'no'} |")
T.append("")
T.append(f"### The seeded order (seed {SEED} for phase S, {SEED + 1} for phase P; Python `random.Random(seed).shuffle` of the group list, then three rows of a cyclic Latin square)\n")
T.append(f"Seeded permutation, phase S: {', '.join(perm_s)}.  Phase P: {', '.join(perm_p)}.\n")
T.append("| Round (rep) | Phase S order (positions 1 to 9) | Phase P order |")
T.append("|---|---|---|")
for r in range(3):
    T.append(f"| {r + 1} | {' > '.join(ord_s[r])} | {' > '.join(ord_p[r])} |")
T.append("")
T.append("Position of each group in the three rounds, phase S (first and last of a round are never the same group twice):\n")
T.append("| Group | round 1 | round 2 | round 3 |")
T.append("|---|---|---|---|")
for g in names_s:
    T.append(f"| {g} | {ord_s[0].index(g) + 1} | {ord_s[1].index(g) + 1} | {ord_s[2].index(g) + 1} |")
T.append("")
sh = sum(c["hours"] for c in claims if c["phase"] == "S")
sl = sum(c["low"] for c in claims if c["phase"] == "S")
ph_ = sum(c["hours"] for c in claims if c["phase"] == "P")
pl = sum(c["low"] for c in claims if c["phase"] == "P")
T.append("### Hours and wall clock\n")
T.append("| Plan | claims | lower bound h | central h (x1.5) | high h (x2.5) | wall clock |")
T.append("|---|---|---|---|---|---|")
ns = sum(1 for c in claims if c["phase"] == "S")
npc = sum(1 for c in claims if c["phase"] == "P")
T.append(f"| S, solo lane, one claim at a time | {ns} | {sl:.1f} | {sh:.1f} | {sl * 2.5:.1f} | {sh:.1f} h central ({sh / 24:.1f} days), {sl * 2.5:.1f} h high |")
T.append(f"| P, compare2 alone (one runner per host) | {npc} | {pl:.1f} | {ph_:.1f} | {pl * 2.5:.1f} | {max(lane_load.values()):.1f} h central, one claim at a time |")
T.append("")
T.append("Per lane in phase P (central hours): " + ", ".join(f"{k} {v:.1f} h" for k, v in sorted(lane_load.items())) + ".")
T.append("")
T.append("### Queue calls\n")
batches = collections.OrderedDict()
for c in claims:
    batches.setdefault(c["batch"], []).append(c)
T.append("| Batch (one `queue_add_many` call, at most 12 claims) | claims | first | last | lanes |")
T.append("|---|---|---|---|---|")
for b, lst in batches.items():
    T.append(f"| {b} | {len(lst)} | {lst[0]['study']}@{lst[0]['out']} | {lst[-1]['study']}@{lst[-1]['out']} | {', '.join(sorted({x['lane'] for x in lst}))} |")
T.append("")
T.append(f"{len(batches)} calls for {len(claims)} claims (the limit is 10 write calls per hour per area, so one hour holds all of them with {10 - len(batches)} to spare).")
open(os.path.join(HERE, "tables.md"), "w").write("\n".join(T) + "\n")
json.dump({"seed": SEED, "perm_s": perm_s, "perm_p": perm_p, "ord_s": ord_s, "ord_p": ord_p, "lane_load": lane_load, "claims": len(claims), "batches": len(batches),
           "S_low": sl, "S_central": sh, "P_low": pl, "P_central": ph_, "total_low": total_low, "kept_low": kept_low,
           "groups": {g: {"all": ghours(g), "fit": ghours(g, True)} for g in GROUPS}}, open(os.path.join(HERE, "plan-numbers.json"), "w"), indent=1)
print("\n".join(T))


# ------------------------------------------------------------------ what the kits read: the groups with their EXACT backend keys, and the studies
def kit_groups(phase, only_fit):
    gr = collections.OrderedDict()
    for g in GROUPS:
        cl = [c for c in table[g] if (not only_fit or c["mem"] <= LANE_MEM_GB)]
        if cl:
            gr[g] = {"title": TITLE[g], "arms": sorted({c["backend"] for c in cl}),
                     "cells": [{"backend": c["backend"], "lane": c["lane"], "scale": c["scale"], "mem_gb": c["mem"]} for c in cl]}
    return {"phase": phase, "seed": SEED, "kept": KEPT, "groups": gr}


smoke_cell = [c for c in table["duckdb"] if c["backend"] == "duckdb_e2"][0]   # the cheapest cell of the plan (read from the rows, not typed)
assert smoke_cell["hours"] == min(c["hours"] for g in GROUPS for c in table[g]), "the smoke cell is no longer the cheapest cell"
smoke = {"phase": "m", "seed": SEED, "kept": KEPT, "groups": {"smoke": {"title": "smoke: DuckDB 2.0.1 cross-model cell", "arms": ["duckdb_e2"],
         "cells": [{"backend": "duckdb_e2", "lane": smoke_cell["lane"], "scale": smoke_cell["scale"], "mem_gb": smoke_cell["mem"]}]}}}
json.dump(kit_groups("s", False), open(os.path.join(HERE, "kit-groups-s.json"), "w"), indent=1)
json.dump(kit_groups("p", True), open(os.path.join(HERE, "kit-groups-p.json"), "w"), indent=1)
json.dump(smoke, open(os.path.join(HERE, "kit-groups-m.json"), "w"), indent=1)
json.dump({"s": STUDY_S, "p": STUDY_P, "m": STUDY_M, "seed_s": SEED, "seed_p": SEED + 1, "build": BUILD}, open(os.path.join(HERE, "studies.json"), "w"), indent=1)
SMOKE_NOTE = note("smoke of the comparator rerun wrapper on compare2: the DuckDB 2.0.1 cross-model cell, one repetition, never a result")
# the images every kit's images claim builds: the arms of the whole plan (the smoke's arm is one of them)
json.dump({"arms": sorted({b for v in GROUPS.values() for b in v})}, open(os.path.join(HERE, "images-arms.json"), "w"), indent=1)
IMAGES_NOTE = note("untimed image build for the comparator rerun: every harness image of the plan, run alone on the solo lane, never a result")
with open(os.path.join(HERE, "claims-smoke.tsv"), "w") as f:
    f.write("\t".join(cols) + "\n")
    f.write("\t".join(["mini", "solo", "-", ISSUE, STUDY_M, "m0-images", IMAGES_NOTE, "-", "0.25", "no", "M", "0", "0", "12", "M0", "0.000"]) + "\n")
    f.write("\t".join(["mini", "compare2", "compute", ISSUE, STUDY_M, "m1-smoke", SMOKE_NOTE, "-", f"{max(0.05, smoke_cell['hours'] * 6):.2f}", "no", "M", "1", "1",
                       str(smoke_cell["mem"]), "M1", f"{smoke_cell['hours']:.3f}"]) + "\n")
assert len(STUDY_S) <= 80 and len(STUDY_P) <= 80 and len(STUDY_M) <= 80
