"""score.py OUTDIR: scores OUTDIR/rows.jsonl by the decision rule of README.md (written before any run). Round 0 is the warm-up and is dropped.
Per unit (wheel-workload-N): ratio arm X / arm A per round (wall_s; us_per_row when the arms touched different row counts), median with a 95% bootstrap
interval (10,000 resamples, seed 1). Verdicts, the share sweep, the cost per row against N, validity (WEAK) and the recommendation are printed as text."""
import json
import random
import statistics
import sys
from collections import defaultdict

rows = [json.loads(line) for line in open(sys.argv[1] + "/rows.jsonl") if line.strip()]
ok = [r for r in rows if r["rc"] == 0 and r["round"] > 0]
bad = [r for r in rows if r["rc"] != 0]
units = defaultdict(lambda: defaultdict(dict))  # unit -> round -> arm -> res
for r in ok:
    units[r["unit"]][r["round"]][r["arm"]] = r["res"]
weak = []


def interval(xs):
    rnd = random.Random(1)
    meds = sorted(statistics.median(rnd.choices(xs, k=len(xs))) for _ in range(10000))
    return meds[249], meds[9749]


def ratios(u, x, y, key):
    out = []
    for d in units[u].values():
        if x in d and y in d and d[y].get(key, 0) > 0:
            out.append(d[x][key] / d[y][key])
    return out


def key_for(u, x, y):
    d = next((d for d in units[u].values() if x in d and y in d), None)
    if d is None:
        return "wall_s"
    return "wall_s" if d[x].get("rows_touched") == d[y].get("rows_touched") else "us_per_row"


def verdict(lo, hi, med):
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03):
        return "no difference"
    return "slower than the reference" if lo > 1.0 else "faster than the reference"


def cmp(u, x, y, gating=True):
    key = key_for(u, x, y)
    xs = ratios(u, x, y, key)
    if len(xs) < 3:
        return "%s/%s: %d clean pairs, too few" % (x, y, len(xs)), None
    lo, hi = interval(xs)
    med = statistics.median(xs)
    width = (hi - lo) / med if med else 9
    note = ""
    if gating and (len(xs) < 10 or width > 0.10):
        note = " WEAK (needs 10 clean pairs and relative width <= 0.10)"
        weak.append("%s %s/%s" % (u, x, y))
    return "%s/%s %s: median %.3f [%.3f, %.3f] over %d clean pairs, %s%s" % (x, y, key, med, lo, hi, len(xs), verdict(lo, hi, med), note), (med, lo, hi)


print("rows %d, kept %d, failed %d (rc != 0), units %d" % (len(rows), len(ok), len(bad), len(units)))
for u in sorted(units):
    arms = sorted({a for d in units[u].values() for a in d})
    print("\n== %s (arms %s) ==" % (u, "".join(arms)))
    for x in "BCDE":
        if x in arms and "A" in arms:
            print(" ", cmp(u, x, "A")[0] + "   [reference: one statement, 50% of the rows]")
    for x in "CDE":
        if x in arms and "B" in arms:
            print(" ", cmp(u, x, "B")[0] + "   [reference: SQL key loop, transactions of 10,000]")
    if "Z" in arms:
        line, r = cmp(u, "Z", "A")
        print(" ", line)
        if r is None or not (r[1] <= 1.0 <= r[2]):
            print("  A/A control NOT clean: no verdict from this unit")
            weak.append(u + " A/A")
    for x, share in (("F", 1), ("G", 10), ("H", 100)):
        if x in arms and "A" in arms:
            print("  share %3d%% vs 50%%:" % share, cmp(u, x, "A", gating=False)[0])
    # recommendation
    best, bestm = "the single statement", 1.0
    for x in "BCD":
        if x in arms and "A" in arms:
            _, r = cmp(u, x, "A", gating=False)
            if r and r[2] < 1.0 and not (r[1] >= 0.97 and r[2] <= 1.03) and r[0] < bestm:
                best, bestm = {"B": "the SQL key loop", "C": "the record-API loop", "D": "the UPSERT loop"}[x], r[0]
    print("  recommendation by the rule:", best)
    if "E" in arms and "B" in arms:
        rs = [d["E"]["peak_rss_mib"] / d["B"]["peak_rss_mib"] for d in units[u].values() if "E" in d and "B" in d and d["B"].get("peak_rss_mib", 0) > 0]
        if rs:
            print("  peak RSS, one transaction / transactions of 10,000: median %.3f (min %.3f, max %.3f)" % (statistics.median(rs), min(rs), max(rs)))
# cost per row against N (statement, key loop, record API), per wheel and workload
print("\n== microseconds per touched row against N (median over kept rounds) ==")
byn = defaultdict(lambda: defaultdict(list))
for r in ok:
    wh, wl, n = r["unit"].split("-")
    if r["arm"] in "ABC":
        byn[(wh, wl, r["arm"])][int(n)].append(r["res"].get("us_per_row", 0))
for k in sorted(byn):
    cells = ["N=%d: %.2f us (%d runs)" % (n, statistics.median(v), len(v)) for n, v in sorted(byn[k].items())]
    print(" ", "%s %s arm %s:" % k, "; ".join(cells))
print("\n== peak RSS (MiB) and disk, medians, information only ==")
info = defaultdict(list)
for r in ok:
    info[(r["unit"], r["arm"])].append((r["res"].get("peak_rss_mib", 0), r["res"].get("db_bytes", 0)))
for k in sorted(info):
    print("  %s arm %s: peak RSS %.0f MiB, db %.1f MiB" % (k[0], k[1], statistics.median(x[0] for x in info[k]), statistics.median(x[1] for x in info[k]) / 1048576))
print("\nfailed runs by unit and arm:")
fc = defaultdict(int)
for r in bad:
    fc[(r["unit"], r["arm"])] += 1
for k, v in sorted(fc.items()):
    ex = next(r["note"] for r in bad if (r["unit"], r["arm"]) == k)
    print("  %s arm %s: %d failed runs, e.g. %s" % (k[0], k[1], v, ex[:200]))
print("\n" + ("WEAK: " + "; ".join(sorted(set(weak))) if weak else "validity: ok"))
