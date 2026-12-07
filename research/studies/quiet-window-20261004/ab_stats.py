"""ab_stats.py OUTDIR TAG PATCH KIND: the repetitions rule (HUNT-PLAN, 2026-10-04) on a quiet-ab.sh output directory.

KIND delcost: metrics FirstOut / LastOut median us per delete (DeleteCost.java).
KIND sqlstats: metrics "point lookup by key" / "100-key range" median us per query (SqlIndexStats.java).
For every JDK and metric: n per arm, each arm's median and range, the ratio of medians stock / patched, a bootstrap 95%
interval of that ratio (each arm resampled with replacement, 10,000 resamples, seed 1), and the two-sided Mann-Whitney
U p. Only the kept outputs are read (suffixed -void/-dirty/-incomplete names are not). Also per arm: cores 2-3 mean
clock (median over runs of the per-run mean of cpu2 and cpu3 cpuinfo_avg_freq), package temperature max, the engine
build line, and for a patched arm whether every run loaded the patched class from /patch.
Run: uv run --with numpy --with scipy python ab_stats.py ...
"""
import glob
import os
import re
import sys

import numpy as np
from scipy.stats import mannwhitneyu

outdir, tag, patch, kind = sys.argv[1:5]
METRICS = {
    "delcost": [("first-out", r"^FirstOut .*median ([\d.]+) us per delete"), ("last-out", r"^LastOut .*median ([\d.]+) us per delete")],
    "sqlstats": [("point lookup by key", r"^point lookup by key\s+median ([\d.]+) us"), ("100-key range", r"^100-key range\s+median ([\d.]+) us")],
}[kind]


def runs(arm, jdk):
    out = []
    for p in sorted(glob.glob(os.path.join(outdir, f"{tag}-{arm}-jdk{jdk}-r*.txt")), key=lambda s: int(re.search(r"-r(\d+)\.txt$", s)[1]) if re.search(r"-r(\d+)\.txt$", s) else 0):
        if not re.search(r"-r\d+\.txt$", p):
            continue  # a suffixed (not kept) attempt
        t = open(p).read()
        rec = {"path": os.path.basename(p)}
        for name, pat in METRICS:
            m = re.search(pat, t, re.M)
            rec[name] = float(m[1]) if m else None
        f = re.search(r"QFREQ cpu2_avg_mhz=(\d+) cpu3_avg_mhz=(\d+)", t)
        rec["mhz"] = (int(f[1]) + int(f[2])) / 2 if f else None
        th = re.search(r"QTHERMAL .*max_during=(\d+)", t)
        rec["tmax"] = int(th[1]) / 1000 if th else None
        e = re.search(r"^engine (\S+ \(build \w{10})", t, re.M)
        rec["engine"] = e[1] if e else None
        j = re.search(r"java ([\d.]+)", t)
        rec["java"] = j[1] if j else None
        pc = re.search(r"PATCHED-CLASS (\S+) loaded from: (\S*)", t)
        rec["patched"] = pc[2] if pc else None
        out.append(rec)
    return out


def boot(a, b, rng, n=10_000):
    ra = np.median(rng.choice(a, (n, len(a))), axis=1)
    rb = np.median(rng.choice(b, (n, len(b))), axis=1)
    return np.percentile(ra / rb, [2.5, 97.5])


rng = np.random.default_rng(1)
print(f"# {tag}: stock vs {patch}, outputs {outdir}\n")
print("| JDK | metric | n stock / n patched | stock median (range) | patched median (range) | stock / patched, ratio of medians | bootstrap 95% interval | Mann-Whitney U p (two-sided) |")
print("|---|---|---|---|---|---|---|---|")
cond = []
for jdk in (25, 21):
    A, B = runs("base", jdk), runs(patch, jdk)
    for name, _ in METRICS:
        a = np.array([r[name] for r in A if r[name] is not None])
        b = np.array([r[name] for r in B if r[name] is not None])
        if len(a) == 0 or len(b) == 0:
            continue
        lo, hi = boot(a, b, rng)
        p = mannwhitneyu(a, b, alternative="two-sided", method="auto").pvalue
        print(f"| {jdk} | {name} | {len(a)} / {len(b)} | {np.median(a):.2f} ({a.min():.2f} to {a.max():.2f}) | "
              f"{np.median(b):.2f} ({b.min():.2f} to {b.max():.2f}) | {np.median(a) / np.median(b):.3f} | [{lo:.3f}, {hi:.3f}] | {p:.2g} |")
    if kind == "delcost":
        for arm, R in (("stock", A), (patch, B)):
            fo = np.array([r["first-out"] for r in R if r["first-out"] is not None])
            lo_ = np.array([r["last-out"] for r in R if r["last-out"] is not None])
            if len(fo) and len(lo_):
                cond.append(f"JDK {jdk} {arm}: first-out / last-out, ratio of medians {np.median(fo) / np.median(lo_):.3f}")
    for arm, R in (("stock", A), (patch, B)):
        mhz = [r["mhz"] for r in R if r["mhz"]]
        tm = [r["tmax"] for r in R if r["tmax"]]
        eng = sorted({r["engine"] for r in R if r["engine"]})
        jv = sorted({r["java"] for r in R if r["java"]})
        pat = sorted({str(r["patched"]) for r in R})
        clk = f"cores 2-3 mean clock median {np.median(mhz):.0f} MHz (range {min(mhz):.0f} to {max(mhz):.0f})" if mhz else "no clock samples"
        tmp = f"package max {min(tm):.0f} to {max(tm):.0f} C" if tm else "no temperature samples"
        cond.append(f"JDK {jdk} {arm}: n={len(R)}, {clk}, {tmp}, engine {eng}, java {jv}, patched class from {pat}")
print()
for c in cond:
    print("- " + c)
