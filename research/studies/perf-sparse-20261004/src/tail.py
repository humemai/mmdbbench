"""Which queries make the tail? Joins the per-query TSVs SparseHunt writes (<tag>-<op>.tsv, <tag>-blocks.tsv).

    python tail.py out/jfr/<tag> [op ...]

For each op: the median latency over the timed rounds per query, then
  * Spearman rank correlation of latency with posting mass, nnz, the serial scorer's resolved weights and decoded blocks
  * a least-squares fit latency = a + b * posting_mass (ms, ns per posting) and the fit's R^2
  * the slowest 1% of queries: their mean nnz, posting mass, resolved share, and the latency of the same queries
    under every other op (so the tail of one op can be read against a control)
"""
import csv
import statistics
import sys


def load(path):
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def rank(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    for k, i in enumerate(order):
        r[i] = k
    return r


def spearman(a, b):
    ra, rb = rank(a), rank(b)
    ma, mb = statistics.mean(ra), statistics.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den


def fit(x, y):
    mx, my = statistics.mean(x), statistics.mean(y)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    a = my - b * mx
    ss = sum((c - (a + b * xx)) ** 2 for xx, c in zip(x, y))
    st = sum((c - my) ** 2 for c in y)
    return a, b, 1 - ss / st


prefix = sys.argv[1]
ops = sys.argv[2:]
blocks = load(prefix + "-blocks.tsv")
mass = [float(r["posting_mass"]) for r in blocks]
nnz = [float(r["nnz"]) for r in blocks]
res = [float(r["weights_resolved"]) for r in blocks]
dec = [float(r["blocks_decoded"]) for r in blocks]
tot = [float(r["blocks_total"]) for r in blocks]
lat = {}
split = {}
for op in ops:
    rows = load(f"{prefix}-{op}.tsv")
    cols = [c for c in rows[0] if c.startswith("ms_r")]
    lat[op] = [statistics.median(float(r[c]) for c in cols) for r in rows]
    split[op] = [int(r["split_last_round"]) for r in rows]
n = len(mass)
print(f"queries {n}; serial scorer resolves {sum(res) / sum(mass):.3f} of the posting mass, decodes {sum(dec) / sum(tot):.3f} of the blocks")
for op in ops:
    y = lat[op]
    a, b, r2 = fit(mass, y)
    s = sorted(y)
    print(f"\n== {op}: p50 {s[n // 2]:.3f} p99 {s[int(n * 0.99)]:.3f} ms; split on {sum(split[op])} queries")
    print(f"   spearman vs posting mass {spearman(y, mass):.3f}, nnz {spearman(y, nnz):.3f}, "
          f"resolved weights {spearman(y, res):.3f}, decoded blocks {spearman(y, dec):.3f}")
    print(f"   fit: {a:.3f} ms + {b * 1e6:.2f} ns per posting of mass, R^2 {r2:.3f}")
    if sum(res):
        a2, b2, r22 = fit(res, y)
        print(f"   fit on resolved weights: {a2:.3f} ms + {b2 * 1e6:.2f} ns per resolved weight, R^2 {r22:.3f}")
    tail = sorted(range(n), key=lambda i: -y[i])[: max(1, n // 100)]
    body = sorted(range(n), key=lambda i: y[i])[n // 4: 3 * n // 4]
    for name, ids in (("slowest 1%", tail), ("middle 50%", body)):
        line = (f"   {name:10s}: nnz {statistics.mean(nnz[i] for i in ids):5.1f}, mass {statistics.mean(mass[i] for i in ids):9.0f}, "
                f"resolved/mass {statistics.mean(res[i] / mass[i] for i in ids):.3f}, decoded/total blocks "
                f"{statistics.mean(dec[i] / tot[i] for i in ids):.3f}, split {sum(split[op][i] for i in ids)}/{len(ids)}")
        others = ", ".join(f"{o} {statistics.mean(lat[o][i] for i in ids):.2f}" for o in ops)
        print(line + f"\n               mean ms: {others}")

# Split balance (Luca's second hypothesis on #8553): for the queries the adaptive path split, the ratio of the split
# latency to the serial latency of the same query. A perfectly balanced 2-way split of a 2-core run sits near 0.5 plus
# the range overhead; a range that holds most of the work pushes it towards 1.
if "idx" in lat and "serial" in lat:
    sp = [i for i in range(n) if split["idx"][i]]
    ratio = {i: lat["idx"][i] / lat["serial"][i] for i in sp}
    rs = sorted(ratio.values())
    q = lambda p: rs[min(len(rs) - 1, int(p * len(rs)))]
    print(f"\n== split balance: {len(sp)} split queries, idx/serial per query p10 {q(0.1):.2f} p50 {q(0.5):.2f} p90 {q(0.9):.2f}")
    tail_s = sorted(range(n), key=lambda i: -lat["serial"][i])[: max(1, n // 100)]
    tail_i = sorted(range(n), key=lambda i: -lat["idx"][i])[: max(1, n // 100)]
    for name, ids in (("slowest 1% by serial", tail_s), ("slowest 1% by idx", tail_i)):
        r = [ratio[i] for i in ids if i in ratio]
        print(f"   {name}: split {len(r)}/{len(ids)}, idx/serial mean {statistics.mean(r) if r else float('nan'):.2f}")
    uns = [i for i in range(n) if not split["idx"][i]]
    if uns:
        print(f"   not split ({len(uns)}): mean posting mass {statistics.mean(mass[i] for i in uns):.0f}, "
              f"idx/serial mean {statistics.mean(lat['idx'][i] / lat['serial'][i] for i in uns):.2f}")
