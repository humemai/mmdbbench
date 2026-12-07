"""Every figure of the tail kernel and size threshold study (humemai/tiervec#275, ranks 2 and 6), by PREREG.md."""

import os
import statistics
import sys
from pathlib import Path

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
from common import boot, clean_rounds, fmt, read_runs  # noqa: E402

ROWS_BUILT = 1.4  # rows built per row written of the default tier without the seal by age, results/275 (screen S26)
label, out = sys.argv[1:]
smoke = label == "smoke"
need = 1 if smoke else 8
runs = read_runs(out)
sizes = sorted({int(r["cell"].split(".")[1]) for r in runs})
datas = [d for d in ("gen384", "db768", "db1536") if any(r["cell"].startswith(d + ".") for r in runs)]


def parse(path):
    res = {"timed": {}, "target": {}, "recall": {}}
    for line in Path(path).read_text().splitlines():
        f = line.split("\t")
        if f[0] == "timed":
            key = (f[1], int(f[2]))
            res["timed"].setdefault(key, []).append(float(f[4]))
            res["recall"][key] = float(f[6])
        elif f[0] == "target":
            res["target"][float(f[1])] = (int(f[2]), int(f[3]))
        elif f[0] == "build":
            res["build_us"] = float(f[1])
        elif f[0] == "done":
            res["done"] = True
    assert res.get("done"), f"{path} is incomplete"
    res["p50"] = {k: statistics.median(v) for k, v in res["timed"].items()}
    return res


cells = {}
for d in datas:
    for n in sizes:
        c = f"{d}.{n}"
        rs = clean_rounds(runs, c, ["jvm"])
        cells[c] = [parse(Path(out) / "units" / f"r{r:02d}-{c}-jvm.out") for r in rs]


def matched(x, t):
    """p50 of the graph at recall t in one run: linear in recall between the two widths around it; (us, status)."""
    hi, lo = x["target"][t]
    if hi < 0:
        return None, "unreached"
    p_hi, r_hi = x["p50"][("graph", hi)], x["recall"][("graph", hi)]
    if lo < 0:
        return p_hi, "floor"
    p_lo, r_lo = x["p50"][("graph", lo)], x["recall"][("graph", lo)]
    w = 1.0 if r_hi == r_lo else (t - r_lo) / (r_hi - r_lo)
    return p_lo + w * (p_hi - p_lo), "ok"


def validity(c):
    xs = cells[c]
    if len(xs) < need:
        return "WEAK"
    m = statistics.median(x["p50"][("fp32-aa", 0)] / x["p50"][("fp32", 0)] for x in xs)
    return "ok" if 0.97 <= m <= 1.03 else "INVALID"


def verdict(r):
    if r[0] <= 0.90 and r[2] < 1:
        return "FASTER"
    if r[0] >= 1 / 0.90 and r[1] > 1:
        return "SLOWER"
    return "NO CLAIM"


print(f"tiervec#275 ranks 2 and 6, label {label}" + ("  (SMOKE: a setup check, never a result)" if smoke else ""))
print(f"clean rounds needed {need}; ratios are per clean round, median [95% interval]\n")
print("Validity (A/A: second fp32 scan over the first, valid within 0.97 to 1.03)")
print("| cell | clean rounds | A/A | validity |\n|---|---:|---|---|")
for c, xs in cells.items():
    aa = fmt(boot([x["p50"][("fp32-aa", 0)] / x["p50"][("fp32", 0)] for x in xs])) if xs else "-"
    print(f"| {c} | {len(xs)} | {aa} | {validity(c)} |")

print("\nRank 2: tail scan, SQ8 over fp32 (p50), recall@10 against the fp32 scan")
print("| cell | fp32 p50 us | r2 ratio | r2 recall | r2 | r5 ratio | r5 recall | r5 | r10 ratio | r10 recall | r10 |")
print("|---|---:|---|---:|---|---|---:|---|---|---:|---|")
r2 = {}
for c, xs in cells.items():
    if not xs:
        continue
    row = [c, f"{statistics.median(x['p50'][('fp32', 0)] for x in xs):.2f}"]
    for f in (2, 5, 10):
        r = boot([x["p50"][(f"sq8-r{f}", 0)] / x["p50"][("fp32", 0)] for x in xs])
        rec = min(x["recall"][(f"sq8-r{f}", 0)] for x in xs)
        say = verdict(r) if validity(c) == "ok" else validity(c)
        r2[(c, f)] = (say, rec)
        row += [fmt(r), f"{rec:.4f}", say]
    print("| " + " | ".join(row) + " |")
for f in (2, 5, 10):
    key = [(c, f) for c in cells if int(c.split(".")[1]) in (2000, 8000)]
    judged = len(key) == 6 and all(k in r2 and r2[k][0] not in ("WEAK", "INVALID") for k in key)
    if not judged:
        print(f"factor {f}: NOT JUDGED (a cell at 2,000 or 8,000 rows is missing, weak, or invalid)")
        continue
    good = all(r2[k][0] == "FASTER" and r2[k][1] >= 0.99 for k in key)
    slow = [c for (c, g), (s, _) in r2.items() if g == f and c.endswith(".500") and s == "SLOWER"]
    print(f"factor {f}: {'CANDIDATE for tailQuant=SQ8' if good and not slow else 'not a candidate'}"
          + (f" (slower at 500 rows: {slow})" if slow else ""))

print("\nRank 6: one sealed graph over the exact fp32 scan (p50) at matched recall@10")
print("| cell | target | ef hi/lo | status | graph p50 us | graph/scan | reading | build us/row | searches per written row to pay the build |")
print("|---|---:|---|---|---:|---|---|---:|---:|")
r6 = {}
for c, xs in cells.items():
    if not xs:
        continue
    build = statistics.median(x["build_us"] for x in xs)
    for t in (0.95, 0.99):
        got = [matched(x, t) for x in xs]
        hi, lo = xs[0]["target"][t]
        status = got[0][1]
        if any(g[1] == "unreached" for g in got):
            r6[(c, t)] = "NOT JUDGED"
            print(f"| {c} | {t} | - | unreached | - | - | NOT JUDGED | {build:.1f} | - |")
            continue
        ratio = boot([g[0] / x["p50"][("fp32", 0)] for g, x in zip(got, xs)])
        v = validity(c)
        say = v if v != "ok" else {"FASTER": "GRAPH FASTER", "SLOWER": "SCAN FASTER", "NO CLAIM": "NO CLAIM"}[verdict(ratio)]
        # a floor figure is the graph at a recall above the target: it bounds the graph's time from above only
        if status == "floor" and say == "SCAN FASTER":
            say = "SCAN FASTER (graph at its narrowest width, above the target)"
        r6[(c, t)] = say
        g = statistics.median(g[0] for g in got)
        s = statistics.median(x["p50"][("fp32", 0)] for x in xs)
        pay = f"{ROWS_BUILT * build / (s - g):.1f}" if s > g else "never"
        print(f"| {c} | {t} | {hi}/{lo if lo >= 0 else '-'} | {status} | {g:.2f} | {fmt(ratio)} | {say} | {build:.1f} | {pay} |")

print("\nCrossover: the smallest size from which the graph is faster at that and every larger size measured")
for d in datas:
    for t in (0.95, 0.99):
        cross = None
        for n in reversed(sizes):
            if r6.get((f"{d}.{n}", t)) == "GRAPH FASTER":
                cross = n
            else:
                break
        print(f"  {d} at {t}: {cross if cross else 'none up to ' + str(sizes[-1])}")

at = {n: [r6.get((f"{d}.{n}", 0.99)) for d in ("gen384", "db768", "db1536")] for n in sizes}
judged = lambda n: n in at and all(s and s not in ("WEAK", "INVALID", "NOT JUDGED") for s in at[n])  # noqa: E731
print("\nsmallLimit (today 1,000), read at target 0.99")
if not (judged(500) and judged(1000) and judged(2000)):
    print("  NOT JUDGED: a cell at 500, 1,000, or 2,000 rows is missing, weak, invalid, or unreached")
elif all(s == "GRAPH FASTER" for s in at[500]):
    print("  candidate for lowering: the graph is faster at 500 rows on every data set")
elif not any(s == "GRAPH FASTER" for n in (1000, 2000) for s in at[n]):
    top = 2000
    for n in sizes:
        if n > top and judged(n) and not any(s == "GRAPH FASTER" for s in at[n]) and all(
                m in (2000,) or (judged(m) and not any(s == "GRAPH FASTER" for s in at[m])) for m in sizes if 2000 <= m < n):
            top = n
    print(f"  candidate for raising: the graph is faster on no data set up to {top} rows")
else:
    print("  stays: neither condition holds")
