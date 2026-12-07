"""#283 theory tests over the existing run files (no new runs).

usage: uv run --no-project python age.py <tiervec worktree> > age.txt

For every arm of step 1, S29 and S30 it prints, from the GEN / INDEG / SELFHIST / SELFLOST lines:
  T1  lost rate of the self searches by the age of the searched row (checkpoint minus the generation that added it), checkpoints 6..10
  T2  mean layer-0 in-degree by age, checkpoints 6..10 (rows weighted)
  T3  per checkpoint: lost, mean degree, recall at ef 10 / 20 / 100
  T4  base rows only (from=0): lost rate at checkpoint 0, 1, 2, 5, 10
  T5  lost rate by age and in-degree band (age 0 against age 1+), checkpoints 6..10
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

wt = Path(sys.argv[1])
RUNS = [
    ("step1", "gen", "results/283/synthetic-1m/runs"),
    ("step1", "dbp", "results/283/dbpedia-100k/runs"),
    ("S29", "gen", "results/screen/46495528488"),
    ("S29", "dbp", "results/screen/46491977591"),
    ("S30", "gen", "results/screen/46513541772"),
    ("S30", "dbp", "results/screen/46508851532"),
]
KV = re.compile(r"(\w+)=(\S+)")
BANDS = [(0, 4), (5, 8), (9, 16), (17, 24), (25, 32), (33, 10**9)]


def band(d):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= d <= hi:
            return i
    raise ValueError(d)


def parse(p):
    gen, indeg, selfhist, lost = {}, {}, {}, []
    for line in p.read_text().splitlines():
        tag, _, rest = line.partition(" ")
        if tag not in ("GEN", "INDEG", "SELFHIST", "SELFLOST"):
            continue
        kv = dict(KV.findall(rest))
        g = int(kv["g"])
        if tag == "GEN":
            gen[g] = kv
        elif tag in ("INDEG", "SELFHIST"):
            hist = [int(x) for x in kv["hist"].split(",")]
            (indeg if tag == "INDEG" else selfhist)[(g, int(kv["from"]))] = (int(kv["rows"]), float(kv["mean"]), hist)
        else:
            lost.append((g, int(kv["from"]), int(kv["indeg"]), int(kv["level"]), int(kv["ef20"]), int(kv["ef100"])))
    return gen, indeg, selfhist, lost


def agebin(a):
    return "0" if a == 0 else "1" if a == 1 else "2-3" if a <= 3 else "4+"


AGES = ["0", "1", "2-3", "4+"]
for study, shape, d in RUNS:
    files = sorted((wt / d).rglob("release.tier-*.c20.txt"))
    if not files:
        print(f"MISSING {d}")
        continue
    for f in files:
        arm = f.name.split(".")[1]
        gen, indeg, selfhist, lost = parse(f)
        key = f"{study} {shape} {arm}"
        print(f"== {key}  ({f.relative_to(wt)})")
        # T3
        for g in sorted(gen):
            k = gen[g]
            rows = sum(v[0] for (gg, _), v in indeg.items() if gg == g)
            deg = sum(v[0] * v[1] for (gg, _), v in indeg.items() if gg == g) / rows
            print(f"T3 {key} g={g} lost={k['selfLost']} degree={deg:.2f} recall10={k['recall']} recall20={k['recallEf20']} recall100={k['recallEf100']} dist={k['searchFullPerQuery']}")
        # T1 / T2
        srch, lst, inrows, insum = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(float)
        for (g, fr), (rows, mean, _) in selfhist.items():
            if 6 <= g <= 10:
                srch[agebin(g - fr)] += rows
        for g, fr, *_ in lost:
            if 6 <= g <= 10:
                lst[agebin(g - fr)] += 1
        for (g, fr), (rows, mean, _) in indeg.items():
            if 6 <= g <= 10:
                inrows[agebin(g - fr)] += rows
                insum[agebin(g - fr)] += rows * mean
        for a in AGES:
            if srch[a]:
                print(f"T1 {key} age={a} lost={lst[a]} searched={srch[a]} rate={lst[a] / srch[a]:.4f} | T2 meanIndeg={insum[a] / inrows[a]:.2f} rows={inrows[a]}")
        tot_s, tot_l = sum(srch.values()), sum(lst.values())
        print(f"T1 {key} age=all lost={tot_l} searched={tot_s} rate={tot_l / tot_s:.4f}")
        # T4
        for g in (0, 1, 2, 5, 10):
            if (g, 0) in selfhist:
                n = selfhist[(g, 0)][0]
                l = sum(1 for x in lost if x[0] == g and x[1] == 0)
                print(f"T4 {key} g={g} base rows: lost={l} searched={n} rate={l / n:.4f} meanIndeg={indeg[(g, 0)][1]:.2f}")
        # T5
        s5, l5 = defaultdict(int), defaultdict(int)
        for (g, fr), (rows, mean, hist) in selfhist.items():
            if 6 <= g <= 10:
                a = "new" if g == fr else "old"
                for dg, c in enumerate(hist):
                    s5[(a, band(dg))] += c
        for g, fr, dg, *_ in lost:
            if 6 <= g <= 10:
                l5[("new" if g == fr else "old", band(dg))] += 1
        for a in ("new", "old"):
            cells = []
            for i, (lo, hi) in enumerate(BANDS):
                n = s5[(a, i)]
                cells.append(f"{lo}-{hi if hi < 10**9 else ''}:{l5[(a, i)]}/{n}={(l5[(a, i)] / n if n else float('nan')):.4f}")
            print(f"T5 {key} {a} " + " ".join(cells))
        lv = sum(1 for x in lost if 6 <= x[0] <= 10 and x[3] >= 1)
        print(f"T6 {key} lost rows 6..10 with level>=1: {lv} of {tot_l}; found at ef20 {sum(x[4] for x in lost if 6 <= x[0] <= 10)}, at ef100 {sum(x[5] for x in lost if 6 <= x[0] <= 10)}")
