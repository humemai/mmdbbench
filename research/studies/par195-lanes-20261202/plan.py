#!/usr/bin/env python3
"""plan.py FOLDER: FOLDER/cells.json -> FOLDER/schedule.json, claims.tsv, estimate.txt. Seeded; the same input gives the same bytes.

Rounds. Five rounds, each cell once per round as a data run. Cells are in five classes (inventory.py). In round r a cell of class i is paired with a
cell of class (r - i) mod 5, so over the five rounds every cell has exactly one neighbour of each class. Inside a class pair, cells are matched by
solo wall time with a seeded jitter, so partners take similar times. A cell without a free partner of that class gets a `standin` of it (filler only).
Positions. The pairs of all rounds are a graph; slot A and B are given by walking it as Euler circuits, so every cell has 2 or 3 data runs in each.
Anchors. Every cell whose solo wall is at most ANCHOR_MAX_S gets one run alone in a slot, half in A and half in B within each class, over the rounds.
Solo checks. Two short cells per class run alone at the solo width at the start and again at the end."""
import collections
import json
import math
import os
import random
import sys

SEED = 20261202
ANCHOR_MAX_S = 900
CHECK_MAX_S = 120
CLAIM_MAX_PRED_S = 3 * 3600
UNIT_OVERHEAD_S = 15
STUDY_NAME = "cmp-par195-2612-s-20261202"
CLASSES = ("memory", "disk", "compute", "heat", "light")


def key(cell):
    """Two cells with the same key would name their containers alike (a dense cell and its second pass): never together."""
    return cell.replace(" multipass", "")


def make_rounds(cells, rng):
    wall = {c["id"]: c["median_wall_s"] for c in cells}
    byclass = {i: sorted(c["id"] for c in cells if c["class"] == k) for i, k in enumerate(CLASSES)}
    rounds = []
    for r in range(5):
        pairs = []
        for i in range(5):
            j = (r - i) % 5
            if j < i:
                continue
            order = {}
            for x in byclass[i] + (byclass[j] if j != i else []):
                order[x] = wall[x] * math.exp(rng.gauss(0, 0.3))
            a = sorted(byclass[i], key=lambda x: -order[x])
            b = a if j == i else sorted(byclass[j], key=lambda x: -order[x])
            free_a, free_b = list(a), (None if j == i else list(b))
            while free_a:
                x = free_a.pop(0)
                pool = free_a if j == i else free_b
                y = next((v for v in pool if key(v) != key(x)), None)
                if y is None:
                    pairs.append((x, standin(byclass[j], x, wall), True))
                else:
                    pool.remove(y)
                    pairs.append((x, y, False))
            for y in free_b or []:
                pairs.append((y, standin(byclass[i], y, wall), True))
        rounds.append(pairs)
    return rounds


def standin(pool, target, wall):
    got = [v for v in pool if key(v) != key(target)]
    if not got:
        raise SystemExit(f"no stand-in for {target}")
    return min(got, key=lambda v: (abs(math.log(wall[v] / wall[target])) if wall[v] and wall[target] else 0, v))


def orient(rounds, rng):
    """{(round, pair index): True when the pair's first cell takes slot A}: Euler circuits over the pairs, a stand-in pair ending at a dummy."""
    edges, adj = [], collections.defaultdict(list)

    def add(u, v, tag):
        adj[u].append(len(edges))
        adj[v].append(len(edges))
        edges.append((u, v, tag))

    for r, pairs in enumerate(rounds):
        for n, (x, y, stand) in enumerate(pairs):
            add(x, "" if stand else y, (r, n))
    for v in sorted(k for k in adj if k and len(adj[k]) % 2):
        add(v, "", None)
    used, first = set(), {}
    for v in adj:
        rng.shuffle(adj[v])
    for start in sorted(adj):
        stack = [start]
        while stack:
            u = stack[-1]
            while adj[u] and adj[u][-1] in used:
                adj[u].pop()
            if not adj[u]:
                stack.pop()
                continue
            e = adj[u].pop()
            used.add(e)
            a, b, tag = edges[e]
            v = b if u == a else a
            if tag is not None:
                first[tag] = (u == a)   # walked from u to v: u takes A
            stack.append(v)
    return first


def build(cells):
    rng = random.Random(SEED)
    info = {c["id"]: c for c in cells}
    wall = {c["id"]: c["median_wall_s"] for c in cells}
    rounds = make_rounds(cells, rng)
    first = orient(rounds, rng)
    per_round = []
    for r, pairs in enumerate(rounds):
        units = []
        for n, (x, y, stand) in enumerate(pairs):
            sx, sy = ("A", "B") if first[(r, n)] else ("B", "A")
            runs = [{"slot": sx, "cell": x, "role": "data"}, {"slot": sy, "cell": y, "role": "standin" if stand else "data"}]
            units.append({"kind": "pair", "round": r + 1, "runs": sorted(runs, key=lambda q: q["slot"])})
        per_round.append(units)
    k = 0
    for ci, cls in enumerate(CLASSES):
        got = sorted(c["id"] for c in cells if c["class"] == cls and c["median_wall_s"] <= ANCHOR_MAX_S)
        rng.shuffle(got)
        for i, cell in enumerate(got):
            per_round[k % 5].append({"kind": "anchor", "round": k % 5 + 1, "runs": [{"slot": "AB"[(i + ci) % 2], "cell": cell, "role": "anchor"}]})
            k += 1
    checks = []
    for cls in CLASSES:
        got = sorted(c["id"] for c in cells if c["class"] == cls and c["median_wall_s"] <= CHECK_MAX_S)
        checks += rng.sample(got, min(2, len(got)))

    def check_units(rnd):
        return [{"kind": "solocheck", "round": rnd, "runs": [{"slot": "S", "cell": c, "role": "solocheck"}]} for c in checks]

    def pred(u):
        return max(wall[q["cell"]] for q in u["runs"] if q["role"] != "standin") + UNIT_OVERHEAD_S

    claims, n = [], 0
    for units in per_round:
        rng.shuffle(units)
        chunk, t = [], 0
        for u in units:
            if chunk and t + pred(u) > CLAIM_MAX_PRED_S:
                claims.append(chunk)
                chunk, t = [], 0
            chunk.append(u)
            t += pred(u)
        claims.append(chunk)
    claims[0] = check_units(0) + claims[0]
    claims[-1] = claims[-1] + check_units(6)
    named = {}
    for i, chunk in enumerate(claims, 1):
        for u in chunk:
            n += 1
            u["id"] = f"u{n:03d}"
        named[f"q{i:02d}"] = {"units": chunk, "predicted_s": round(sum(pred(u) for u in chunk))}
    named["m1"] = smoke(info, wall, checks)
    return {"seed": SEED, "study": STUDY_NAME, "rounds": 5, "check_cells": checks, "claims": named}


def smoke(info, wall, checks):
    """Short cells that touch every path once: an uneven pair (filler and its removal), the dense second pass beside a lifecycle cell, the CrateDB tree
    beside a served cell, an anchor in slot B, and a solo check. Never data."""
    ids = sorted(info, key=lambda c: (wall[c], c))
    served = [c for c in ids if info[c]["footprint_gb"] and info[c].get("study") == "b5" and "/duckdb" not in c and "ladybug" not in c]

    def pick(cond, pool=ids):
        got = [c for c in pool if cond(c)]
        return got[0] if got else None

    a = pick(lambda c: "/duckdb_e2/" in c)
    b = pick(lambda c: not c.startswith("l2/") and 60 <= wall[c] <= 200, served)
    mp = pick(lambda c: c.endswith("multipass"))
    lc = pick(lambda c: info[c]["study"] == "sdblife" and "/lc10k/" in c and wall[c] >= 20)
    cr = pick(lambda c: info[c]["study"] == "crate")
    sv = pick(lambda c: wall[c] >= 20 and c not in (b, mp), served)
    units = []
    for kind, runs in (("pair", [(a, "A", "data"), (b, "B", "data")]), ("pair", [(mp, "A", "data"), (lc, "B", "data")]),
                       ("pair", [(sv, "A", "standin"), (cr, "B", "data")]), ("anchor", [(sv, "B", "anchor")]), ("solocheck", [(a, "S", "solocheck")])):
        if all(c for c, _, _ in runs):
            units.append({"id": f"m{len(units) + 1}", "kind": kind, "round": 1, "runs": [{"slot": s, "cell": c, "role": r} for c, s, r in runs]})
    return {"units": units, "predicted_s": round(sum(max(wall[q["cell"]] for q in u["runs"] if q["role"] != "standin") + 30 for u in units))}


def balance(schedule, cells):
    """The properties the registration states, counted from the schedule itself; raises when one does not hold."""
    cls = {c["id"]: c["class"] for c in cells}
    neigh, pos = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for name, body in schedule["claims"].items():
        if not name.startswith("q"):
            continue
        for u in body["units"]:
            if u["kind"] != "pair":
                continue
            assert len({q["slot"] for q in u["runs"]}) == 2 and key(u["runs"][0]["cell"]) != key(u["runs"][1]["cell"]), u
            for q in u["runs"]:
                if q["role"] == "data":
                    other = next(x for x in u["runs"] if x is not q)
                    neigh[q["cell"]][cls[other["cell"]]] += 1
                    pos[q["cell"]][q["slot"]] += 1
    for c in cls:
        assert dict(neigh[c]) == {k: 1 for k in CLASSES}, (c, dict(neigh[c]))
        assert sorted(pos[c].values()) == [2, 3], (c, dict(pos[c]))
    a = collections.Counter(q["slot"] for b in schedule["claims"].values() for u in b["units"] if u["kind"] == "anchor" and u["id"][0] == "u" for q in u["runs"])
    units = [u for n, b in schedule["claims"].items() if n.startswith("q") for u in b["units"]]
    return {"cells": len(cls), "pairs": sum(u["kind"] == "pair" for u in units),
            "standin_pairs": sum(any(q["role"] == "standin" for q in u["runs"]) for u in units), "anchors": dict(sorted(a.items())),
            "solo_check_runs": sum(u["kind"] == "solocheck" for u in units), "claims": sum(n.startswith("q") for n in schedule["claims"])}


def estimate(schedule, cells):
    info = {c["id"]: c for c in cells}
    lines = ["Predicted hours of the pass, from the median solo wall time of each cell (the runner call, its load included).",
             "A pair lasts as long as its slower data run. f is the slowdown of a cell at 6 cpus beside a neighbour against solo at 12:",
             "f=1 none; f=model: 1.3 for a cell that kept more than 3 cores busy solo, 1.1 for 1.5 to 3, else 1.0 (assumed, not measured).", ""]

    def factor(c, mode):
        if mode == "1":
            return 1.0
        if mode == "2":
            return 1.3
        b = info[c]["load"]["compute"] or 0
        return 1.3 if b > 3 else 1.1 if b > 1.5 else 1.0

    out = {}
    for mode, name in (("1", "f=1"), ("model", "f=model"), ("2", "f=1.3 for every cell")):
        tot = collections.Counter()
        per = {}
        for cname, body in schedule["claims"].items():
            t = 0.0
            for u in body["units"]:
                v = max(info[q["cell"]]["median_wall_s"] * (factor(q["cell"], mode) if u["kind"] != "solocheck" else 1.0)
                        for q in u["runs"] if q["role"] != "standin") + UNIT_OVERHEAD_S
                t += v
                if cname.startswith("q"):
                    tot[u["kind"]] += v
            per[cname] = t / 3600
        total = sum(v for k, v in per.items() if k.startswith("q"))
        out[name] = (total, per)
        lines.append(f"{name:22} total {total:6.1f} h  (pairs {tot['pair'] / 3600:.1f}, anchors {tot['anchor'] / 3600:.1f}, solo checks "
                     f"{tot['solocheck'] / 3600:.1f}); smoke {per['m1'] * 60:.0f} min; longest claim {max(v for k, v in per.items() if k.startswith('q')):.1f} h")
    solo = sum(c["median_wall_s"] for c in cells) * 5 / 3600
    lines.append(f"for comparison: the same five rounds one cell at a time at the solo width: {solo:.1f} h")
    return "\n".join(lines) + "\n", out


def main(argv):
    folder = argv[0]
    cells = json.load(open(os.path.join(folder, "cells.json"), encoding="utf-8"))["cells"]
    s = build(cells)
    facts = balance(s, cells)
    s["balance"] = facts
    with open(os.path.join(folder, "schedule.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=1, sort_keys=True)
        fh.write("\n")
    text, per = estimate(s, cells)
    with open(os.path.join(folder, "estimate.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    mid = per["f=model"][1]
    with open(os.path.join(folder, "claims.tsv"), "w", encoding="utf-8") as fh:
        fh.write("order\thost\tlane\tmemory_gb\tissue\tstudy\tout\testimated hours (not a queue argument)\tnote\n")
        names = ["m1"] + sorted(k for k in s["claims"] if k.startswith("q"))
        for i, name in enumerate(names):
            note = ("smoke of the parallel pass kit: short cells in both slots, judged before the other claims are queued, never a result (mmdbbench#195)"
                    if name == "m1" else
                    f"parallel pass claim {name} of {len(names) - 1}: two comparator cells at once on disjoint cores, compared with their solo rows (mmdbbench#195)")
            fh.write(f"{i}\tmini\tsolo\t48\thumemai/mmdbbench#195\t{s['study']}\t{name}\t{mid[name]:.2f}\t{note}\n")
    print("balance:", json.dumps(facts))
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
