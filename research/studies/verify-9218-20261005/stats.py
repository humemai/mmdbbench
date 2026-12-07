"""stats.py OUTDIR: before (422a5f6e9c) vs after (1addb51950) for the perf-ab.sh outputs, the repetitions rule (HUNT-PLAN,
2026-10-04). Adapted from ../quiet-window-20261004/ab_stats.py; changed: arms before/after, two classes, cores 4-5 clocks.

Per class, JDK and metric: n per arm, each arm's median and range of the per-run values, the ratio of medians
before / after (above 1 means the after arm is faster), a bootstrap 95% interval of that ratio (each arm resampled with
replacement, 10,000 resamples, seed 1), and the two-sided Mann-Whitney U p. Only kept outputs are read (-rN.txt; the
suffixed attempts are not). A run's value is what the repro prints: SqlIndexStats, the median of its three measured
rounds; DmlPlan, the median of its 10 timed rounds (RESULT lines) and the median per-round ratio (RATIO lines).
Conditions per arm: the cores 4-5 pair mean clock (median over runs of the per-run mean of cpuinfo_avg_freq), package
temperature max, load average at the start, how many runs had another container running, and the engine build line.
Run: uv run --with numpy --with scipy python stats.py OUTDIR
"""
import glob
import os
import re
import sys

import numpy as np
from scipy.stats import mannwhitneyu

outdir = sys.argv[1]
CLASSES = {
    "SqlIndexStats": [("point lookup by key", r"^point lookup by key\s+median ([\d.]+) us"),
                      ("100-key range", r"^100-key range\s+median ([\d.]+) us")],
    "DmlPlan": [("UPDATE transaction", r"^RESULT update\s+([\d.]+) us"),
                ("UPDATE planning alone", r"^RESULT update-plan\s+([\d.]+) us"),
                ("SELECT, plan cache", r"^RESULT select\s+([\d.]+) us"),
                ("SELECT, planned each time", r"^RESULT select-nocache\s+([\d.]+) us"),
                ("planning / transaction (in-run ratio)", r"^RATIO update-plan / update: median ([\d.]+)"),
                ("SELECT planned / cached (in-run ratio)", r"^RATIO select-nocache / select: median ([\d.]+)")],
    # the control (src/SelectPlanOnly.java): DmlPlan's two SELECT arms alone
    "SelectPlanOnly": [("SELECT, plan cache", r"^RESULT select\s+([\d.]+) us"),
                       ("SELECT, planned each time", r"^RESULT select-nocache\s+([\d.]+) us"),
                       ("SELECT planned / cached (in-run ratio)", r"^RATIO select-nocache / select: median ([\d.]+)")],
}


def runs(cls, arm, jdk):
    out = []
    for p in glob.glob(os.path.join(outdir, f"{cls}-{arm}-jdk{jdk}-r*.txt")):
        if not re.search(r"-r\d+\.txt$", p):
            continue
        t = open(p).read()
        rec = {"path": os.path.basename(p)}
        for name, pat in CLASSES[cls]:
            m = re.search(pat, t, re.M)
            rec[name] = float(m[1]) if m else None
        f = re.search(r"pair mean (\d+); pkg temp max (\d+) C", t)
        rec["mhz"] = int(f[1]) if f else None
        rec["tmax"] = int(f[2]) if f else None
        ld = re.search(r"^COND before \S+ .*load=([\d.]+)", t, re.M)
        rec["load"] = float(ld[1]) if ld else None
        fs = re.search(r"^FOREIGN start=\[(.*?)\]", t, re.M)
        fe = re.search(r"^FOREIGN end=\[(.*?)\]", t, re.M)
        others = lambda s: [x for x in (s or "").split() if not x.startswith("v9218-")]
        rec["foreign"] = bool(others(fs[1] if fs else "") or others(fe[1] if fe else ""))
        e = re.search(r"engine=buildNumber=(\w{10})", t)
        rec["engine"] = e[1] if e else None
        j = re.search(r"java[ =](2\d\.[\d.]+)", t)
        rec["java"] = j[1] if j else None
        qs = re.search(r"QueryStats.get\(db\) == QueryStats.get\(db\): (\w+)", t)
        rec["same_instance"] = qs[1] if qs else None
        out.append(rec)
    return out


def boot(a, b, rng, n=10_000):
    ra = np.median(rng.choice(a, (n, len(a))), axis=1)
    rb = np.median(rng.choice(b, (n, len(b))), axis=1)
    return np.percentile(ra / rb, [2.5, 97.5])


rng = np.random.default_rng(1)
print(f"# PR #9218: before 422a5f6e9c vs after 1addb51950, outputs {outdir}\n")
for cls, metrics in CLASSES.items():
    if not glob.glob(os.path.join(outdir, f"{cls}-*-r*.txt")):
        continue
    print(f"## {cls}\n")
    print("| JDK | metric | n before / n after | before median (range) | after median (range) | before / after, ratio of medians | bootstrap 95% interval | Mann-Whitney U p (two-sided) |")
    print("|---|---|---|---|---|---|---|---|")
    cond = []
    for jdk in (25, 21):
        A, B = runs(cls, "before", jdk), runs(cls, "after", jdk)
        for name, _ in metrics:
            a = np.array([r[name] for r in A if r[name] is not None])
            b = np.array([r[name] for r in B if r[name] is not None])
            if len(a) == 0 or len(b) == 0:
                continue
            lo, hi = boot(a, b, rng)
            p = mannwhitneyu(a, b, alternative="two-sided", method="auto").pvalue
            print(f"| {jdk} | {name} | {len(a)} / {len(b)} | {np.median(a):.3f} ({a.min():.3f} to {a.max():.3f}) | "
                  f"{np.median(b):.3f} ({b.min():.3f} to {b.max():.3f}) | {np.median(a) / np.median(b):.3f} | [{lo:.3f}, {hi:.3f}] | {p:.2g} |")
        for arm, R in (("before", A), ("after", B)):
            mhz = [r["mhz"] for r in R if r["mhz"]]
            tm = [r["tmax"] for r in R if r["tmax"]]
            ld = [r["load"] for r in R if r["load"] is not None]
            eng = sorted({r["engine"] for r in R if r["engine"]})
            jv = sorted({r["java"] for r in R if r["java"]})
            si = sorted({str(r["same_instance"]) for r in R})
            nf = sum(1 for r in R if r["foreign"])
            cond.append(f"JDK {jdk} {arm}: n={len(R)}, cores 4-5 pair mean clock median {np.median(mhz):.0f} MHz (range {min(mhz):.0f} to {max(mhz):.0f}), "
                        f"package max {min(tm)} to {max(tm)} C, load at start median {np.median(ld):.2f} (range {min(ld):.2f} to {max(ld):.2f}), "
                        f"{nf} of {len(R)} runs with another container running, engine {eng}, java {jv}"
                        + (f", QueryStats.get(db) same instance: {si}" if cls == "SqlIndexStats" else ""))
    print()
    for c in cond:
        print("- " + c)
    print()
