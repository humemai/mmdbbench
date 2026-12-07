"""Markdown tables for the #283 theory issue, from the run files (no figure typed by hand).

usage: uv run --no-project python tables.py <tiervec worktree> <body template> > body.md
The template holds {{A}} .. {{G}}; each is replaced by the table of that name.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

wt = Path(sys.argv[1])
RUNS = [
    ("step 1", "1M generated", "results/283/synthetic-1m/runs"),
    ("step 1", "DBpedia 100k", "results/283/dbpedia-100k/runs"),
    ("S29", "1M generated", "results/screen/46495528488"),
    ("S29", "DBpedia 100k", "results/screen/46491977591"),
    ("S30", "1M generated", "results/screen/46513541772"),
    ("S30", "DBpedia 100k", "results/screen/46508851532"),
]
NAME = {"tier-insert": "`INSERT`", "tier-rebuild": "`REBUILD`", "tier-insert-prune": "`INSERT`, pruning repair (S29)", "tier-insert-keep": "`INSERT`, length-keeping repair (S30)"}
KV = re.compile(r"(\w+)=(\S+)")
BANDS = [(0, 4), (5, 8), (9, 16), (17, 24), (25, 32), (33, 10**9)]
BN = ["0 to 4", "5 to 8", "9 to 16", "17 to 24", "25 to 32", "33 or more"]
CP = range(6, 11)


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
            (indeg if tag == "INDEG" else selfhist)[(g, int(kv["from"]))] = (int(kv["rows"]), float(kv["mean"]), [int(x) for x in kv["hist"].split(",")])
        else:
            lost.append((g, int(kv["from"]), int(kv["indeg"])))
    assert sorted(gen) == list(range(11)), (p, sorted(gen))
    return gen, indeg, selfhist, lost


D = {}
for study, shape, d in RUNS:
    for f in sorted((wt / d).rglob("release.tier-*.c20.txt")):
        D[(study, shape, f.name.split(".")[1])] = parse(f)
assert len(D) == 16, len(D)


def rate(l, n):
    return f"{l / n:.4f} ({l:,}/{n:,})" if n else "none sampled"


def degree(indeg, g):
    rows = sum(v[0] for (gg, _), v in indeg.items() if gg == g)
    return sum(v[0] * v[1] for (gg, _), v in indeg.items() if gg == g) / rows


def table_a(study):
    out = ["| Shape | In-degree | New rows, `INSERT` | New rows, `REBUILD` | Older rows, `INSERT` | Older rows, `REBUILD` |", "|---|---|---|---|---|---|"]
    for shape in ("1M generated", "DBpedia 100k"):
        cells = {}
        for arm in ("tier-insert", "tier-rebuild"):
            s, l = defaultdict(int), defaultdict(int)
            for st in ([study] if isinstance(study, str) else study):
                gen, indeg, selfhist, lost = D[(st, shape, arm)]
                for (g, fr), (_, _, hist) in selfhist.items():
                    if g in CP:
                        for dg, c in enumerate(hist):
                            s[(g == fr, band(dg))] += c
                for g, fr, dg in lost:
                    if g in CP:
                        l[(g == fr, band(dg))] += 1
            cells[arm] = (s, l)
        for i, bn in enumerate(BN):
            row = [shape, bn]
            for new in (True, False):
                for arm in ("tier-insert", "tier-rebuild"):
                    s, l = cells[arm]
                    row.append(rate(l[(new, i)], s[(new, i)]))
            out.append("| " + " | ".join(row) + " |")
        row = [shape, "all"]
        for new in (True, False):
            for arm in ("tier-insert", "tier-rebuild"):
                s, l = cells[arm]
                row.append(rate(sum(v for (n, _), v in l.items() if n == new), sum(v for (n, _), v in s.items() if n == new)))
        out.append("| " + " | ".join(row) + " |")
    return "\n".join(out)


def agebin(a):
    return 0 if a == 0 else 1 if a == 1 else 2 if a <= 3 else 3


AN = ["0 (added by the last merge)", "1", "2 to 3", "4 or more"]


def table_b(studies):
    out = ["| Run | Shape | Merges since the row was added | Lost rate, `INSERT` | Lost rate, `REBUILD` | Mean in-degree, `INSERT` | Mean in-degree, `REBUILD` |", "|---|---|---|---|---|---|---|"]
    for study in studies:
        for shape in ("1M generated", "DBpedia 100k"):
            c = {}
            for arm in ("tier-insert", "tier-rebuild"):
                gen, indeg, selfhist, lost = D[(study, shape, arm)]
                s, l, r, m = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(float)
                for (g, fr), (rows, _, _) in selfhist.items():
                    if g in CP:
                        s[agebin(g - fr)] += rows
                for g, fr, _ in lost:
                    if g in CP:
                        l[agebin(g - fr)] += 1
                for (g, fr), (rows, mean, _) in indeg.items():
                    if g in CP:
                        r[agebin(g - fr)] += rows
                        m[agebin(g - fr)] += rows * mean
                c[arm] = (s, l, r, m)
            for a in range(4):
                i, b = c["tier-insert"], c["tier-rebuild"]
                out.append(f"| {study} | {shape} | {AN[a]} | {rate(i[1][a], i[0][a])} | {rate(b[1][a], b[0][a])} | {i[3][a] / i[2][a]:.2f} | {b[3][a] / b[2][a]:.2f} |")
    return "\n".join(out)


def table_c(studies):
    out = ["| Run | Shape | Checkpoint | Lost rate, `INSERT` | Lost rate, `REBUILD` | Mean in-degree, `INSERT` | Mean in-degree, `REBUILD` |", "|---|---|---|---|---|---|---|"]
    for study in studies:
        for shape in ("1M generated", "DBpedia 100k"):
            for g in (0, 1, 2, 5, 10):
                row = [study, shape, str(g)]
                tail = []
                for arm in ("tier-insert", "tier-rebuild"):
                    gen, indeg, selfhist, lost = D[(study, shape, arm)]
                    row.append(rate(sum(1 for x in lost if x[0] == g and x[1] == 0), selfhist[(g, 0)][0]))
                    tail.append(f"{indeg[(g, 0)][1]:.2f}")
                out.append("| " + " | ".join(row + tail) + " |")
    return "\n".join(out)


def table_c_pooled():
    out = ["| Shape | Checkpoint | Lost rate, `INSERT` | Lost rate, `REBUILD` | `INSERT` / `REBUILD` | Mean in-degree, `INSERT` | Mean in-degree, `REBUILD` |", "|---|---|---|---|---|---|---|"]
    for shape in ("1M generated", "DBpedia 100k"):
        for g in (0, 1, 2, 5, 10):
            v = {}
            for arm in ("tier-insert", "tier-rebuild"):
                l = n = 0
                m = 0.0
                for st in ("step 1", "S29", "S30"):
                    gen, indeg, selfhist, lost = D[(st, shape, arm)]
                    l += sum(1 for x in lost if x[0] == g and x[1] == 0)
                    n += selfhist[(g, 0)][0]
                    m += indeg[(g, 0)][1] / 3
                v[arm] = (l, n, m)
            (li, ni, mi), (lb, nb, mb) = v["tier-insert"], v["tier-rebuild"]
            out.append(f"| {shape} | {g} | {rate(li, ni)} | {rate(lb, nb)} | {(li / ni) / (lb / nb):.2f} | {mi:.2f} | {mb:.2f} |")
    return "\n".join(out)


def table_b_pooled():
    out = ["| Shape | Merges since the row was added | Lost rate, `INSERT` | Lost rate, `REBUILD` | `INSERT` / `REBUILD` | Mean in-degree, `INSERT` | Mean in-degree, `REBUILD` |", "|---|---|---|---|---|---|---|"]
    for shape in ("1M generated", "DBpedia 100k"):
        c = {}
        for arm in ("tier-insert", "tier-rebuild"):
            s, l, r, m = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(float)
            for st in ("step 1", "S29", "S30"):
                gen, indeg, selfhist, lost = D[(st, shape, arm)]
                for (g, fr), (rows, _, _) in selfhist.items():
                    if g in CP:
                        s[agebin(g - fr)] += rows
                for g, fr, _ in lost:
                    if g in CP:
                        l[agebin(g - fr)] += 1
                for (g, fr), (rows, mean_, _) in indeg.items():
                    if g in CP:
                        r[agebin(g - fr)] += rows
                        m[agebin(g - fr)] += rows * mean_
            c[arm] = (s, l, r, m)
        for a in range(4):
            i, b = c["tier-insert"], c["tier-rebuild"]
            out.append(f"| {shape} | {AN[a]} | {rate(i[1][a], i[0][a])} | {rate(b[1][a], b[0][a])} | {(i[1][a] / i[0][a]) / (b[1][a] / b[0][a]):.2f} | {i[3][a] / i[2][a]:.2f} | {b[3][a] / b[2][a]:.2f} |")
    return "\n".join(out)


def mean(gen, key):
    return sum(float(gen[g][key]) for g in CP) / len(CP)


def table_d():
    out = ["| Run | Shape | `ef` 10: `INSERT`, `REBUILD`, difference | `ef` 20: `INSERT`, `REBUILD`, difference | `ef` 100: `INSERT`, `REBUILD`, difference |", "|---|---|---|---|---|"]
    for study in ("step 1", "S29", "S30"):
        for shape in ("1M generated", "DBpedia 100k"):
            gi, gb = D[(study, shape, "tier-insert")][0], D[(study, shape, "tier-rebuild")][0]
            row = [study, shape]
            for key in ("recall", "recallEf20", "recallEf100"):
                a, b = mean(gi, key), mean(gb, key)
                row.append(f"{a:.4f}, {b:.4f}, {b - a:+.4f}")
            out.append("| " + " | ".join(row) + " |")
    return "\n".join(out)


def table_e():
    out = ["| Run | Shape | Merge | Mean lost, 6 to 10 | Mean degree at 10 | Distances per search, 6 to 10 | Distances per search / mean degree |", "|---|---|---|---|---|---|---|"]
    for (study, shape, arm), (gen, indeg, selfhist, lost) in D.items():
        ml = sum(int(gen[g]["selfLost"]) for g in CP) / len(CP)
        ds = mean(gen, "searchFullPerQuery")
        md = sum(degree(indeg, g) for g in CP) / len(CP)
        out.append(f"| {study} | {shape} | {NAME[arm]} | {ml:.1f} | {degree(indeg, 10):.2f} | {ds:.1f} | {ds / md:.2f} |")
    return "\n".join(out)


def table_f():
    out = ["| Shape | Merge | Rows of age 0 with in-degree at most 8 | Mean in-degree, age 0 |", "|---|---|---|---|"]
    for shape in ("1M generated", "DBpedia 100k"):
        for arm in ("tier-insert", "tier-rebuild"):
            gen, indeg, selfhist, lost = D[("step 1", shape, arm)]
            low = tot = 0
            ms = 0.0
            for (g, fr), (rows, mn, hist) in indeg.items():
                if g in CP and g == fr:
                    low += sum(hist[:9])
                    tot += rows
                    ms += rows * mn
            out.append(f"| {shape} | {NAME[arm]} | {low / tot:.4f} ({low:,}/{tot:,}) | {ms / tot:.2f} |")
    return "\n".join(out)



def table_g():
    out = ["| Shape | Lost, `INSERT` | Lost, `REBUILD` | Extra lost rows of `INSERT` | Of these, rows of age 0 | Of these, older rows | Older rows whose layer-0 list a merge rewrites (S29 run) |", "|---|---|---|---|---|---|---|"]
    for shape, d in (("1M generated", "results/screen/46495528488"), ("DBpedia 100k", "results/screen/46491977591")):
        n = {}
        for arm in ("tier-insert", "tier-rebuild"):
            lost = [x for st in ("step 1", "S29", "S30") for x in D[(st, shape, arm)][3]]
            n[arm] = (sum(1 for g, fr, _ in lost if g in CP and g == fr), sum(1 for g, fr, _ in lost if g in CP and g != fr))
        (ni, oi), (nb, ob) = n["tier-insert"], n["tier-rebuild"]
        f = next((wt / d).rglob("release.tier-insert.c20.txt"))
        lists = older = 0
        for line in f.read_text().splitlines():
            kv = dict(KV.findall(line))
            if line.startswith("REPAIR "):
                lists += int(kv["lists"])
            elif line.startswith("GEN ") and int(kv["g"]) >= 1:
                older += int(kv["live"]) - int(kv["added"])
        out.append(f"| {shape} | {ni + oi} | {nb + ob} | {ni + oi - nb - ob} | {ni - nb} | {oi - ob} | {lists / older:.3f} ({lists:,}/{older:,}) |")
    return "\n".join(out)



def ratio_range():
    rs = []
    for shape in ("1M generated", "DBpedia 100k"):
        c = {}
        for arm in ("tier-insert", "tier-rebuild"):
            s, l = defaultdict(int), defaultdict(int)
            for st in ("step 1", "S29", "S30"):
                gen, indeg, selfhist, lost = D[(st, shape, arm)]
                for (g, fr), (_, _, hist) in selfhist.items():
                    if g in CP and g != fr:
                        for dg, n in enumerate(hist):
                            s[band(dg)] += n
                for g, fr, dg in lost:
                    if g in CP and g != fr:
                        l[band(dg)] += 1
            c[arm] = (s, l)
        for i in range(2, 6):
            (si, li), (sb, lb) = c["tier-insert"], c["tier-rebuild"]
            rs.append((li[i] / si[i]) / (lb[i] / sb[i]))
    return f"{min(rs):.2f} to {max(rs):.2f}"


def entries():
    f = next((wt / "results/screen/46495528488").rglob("release.tier-insert.c20.txt"))
    lists = before = dead = 0
    for line in f.read_text().splitlines():
        if line.startswith("REPAIR "):
            kv = dict(KV.findall(line))
            lists += int(kv["lists"]); before += int(kv["before"]); dead += int(kv["dead"])
    return f"{dead / lists:.2f} of the {(before + dead) / lists:.2f} entries"


T = {"A": table_a(["step 1", "S29", "S30"]), "A2": table_a("step 1") + "\n\n" + table_a("S29") + "\n\n" + table_a("S30"), "B": table_b_pooled(), "B2": table_b(["step 1", "S29", "S30"]), "C": table_c_pooled(), "C2": table_c(["step 1", "S29", "S30"]), "D": table_d(), "E": table_e(), "F": table_f(), "G": table_g(), "R": ratio_range()}
body = Path(sys.argv[2]).read_text()
for k, v in T.items():
    assert "{{" + k + "}}" in body, k
    body = body.replace("{{" + k + "}}", v)
assert "{{" not in body
sys.stdout.write(body)
