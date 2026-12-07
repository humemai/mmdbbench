"""summarize.py: tables for the verification of PR #9219 (#9209, #9210, #9200) and PR #9223 (#9094, #9076, #9048), from
out/PHASE/CLASS-ARM-jdkJDK-rN.txt (kept runs only; suffixed attempts are listed but not counted).
Arms: before = CI jars of 1addb51950, after = CI jars of ad42f5f32e. Cores 10-11, see run1.sh.

  cost     #9200 SparseScorerCost: per JDK and way (topK default, topK serial, and the program's own window sketch and
           countDim control), the per-run p50/p99/mean (each run's value is already the median of its 5 timed rounds),
           n per arm, each arm's median and range, the ratio of medians before / after (above 1: after is faster), a
           bootstrap 95% interval of that ratio (each arm resampled with replacement, 10,000 resamples, seed 1), and the
           two-sided Mann-Whitney U p. Also recall@10 and the program's same-ids counts per run.
  miss     #9209 and the COMPACT INDEX variant: per run flushes, queries and misses (recent and old documents).
  block    #9210: per run the compaction of D, the longest overlapping query on D, its share of the compaction, the
           median query before, longest / median, and the same for the control compaction of E.
  conds    per phase, arm and JDK: clock of cores 10-11 (pair mean of cpuinfo_avg_freq), package max temperature, core
           and package throttle deltas of cpu10, load at start, foreign containers, engine build, java.
Run: uv run --with numpy --with scipy python summarize.py [phase...]
"""
import glob
import os
import re
import sys

import numpy as np
from scipy.stats import mannwhitneyu

H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(H, "out")


def kept(phase, cls, arm, jdk):
    ps = sorted(glob.glob(os.path.join(OUT, phase, f"{cls}-{arm}-jdk{jdk}-r*.txt")))
    return [p for p in ps if re.search(r"-r\d+\.txt$", p)]


def cond(t):
    r = {}
    f = re.search(r"pair mean (\d+); pkg temp max (\d+) C", t)
    r["mhz"], r["tmax"] = (int(f[1]), int(f[2])) if f else (None, None)
    th = re.search(r"^THROTTLE core_thr10=(-?\d+) core_thr11=(-?\d+) pkg_thr10=(-?\d+) pkg_thr11=(-?\d+)", t, re.M)
    r["core_thr"], r["pkg_thr"] = (int(th[1]), int(th[3])) if th else (None, None)
    ld = re.search(r"^COND before \S+ .*load=([\d.]+)", t, re.M)
    r["load"] = float(ld[1]) if ld else None
    fs = re.search(r"^FOREIGN start=\[(.*?)\]", t, re.M)
    fe = re.search(r"^FOREIGN end=\[(.*?)\]", t, re.M)
    others = lambda s: [x for x in (s or "").split() if not x.startswith("v9219-")]
    r["foreign"] = sorted(set(others(fs[1] if fs else "") + others(fe[1] if fe else "")))
    e = re.search(r"engine=buildNumber=(\w{10})", t)
    r["engine"] = e[1] if e else None
    j = re.search(r"java[ =](2\d\.[\d.]+)", t)
    r["java"] = j[1] if j else None
    v = re.search(r"^VERDICT (\S+)", t, re.M)
    r["verdict"] = v[1] if v else None
    w = re.search(r"^WALL ([\d.]+)", t, re.M)
    r["wall"] = float(w[1]) if w else None
    return r


def conds_lines(phase, cls):
    out = []
    for jdk in (25, 21):
        for arm in ("before", "after"):
            R = [cond(open(p).read()) for p in kept(phase, cls, arm, jdk)]
            if not R:
                continue
            g = lambda k: [x[k] for x in R if x[k] is not None]
            fr = sorted({f for x in R for f in x["foreign"]})
            out.append(f"- {cls} JDK {jdk} {arm}: n={len(R)}, cores 10-11 pair mean clock {min(g('mhz'))} to {max(g('mhz'))} MHz "
                       f"(median {np.median(g('mhz')):.0f}), package max {min(g('tmax'))} to {max(g('tmax'))} C, cpu10 core throttle "
                       f"delta {min(g('core_thr'))} to {max(g('core_thr'))}, package throttle delta {min(g('pkg_thr'))} to {max(g('pkg_thr'))}, "
                       f"load at start {min(g('load')):.2f} to {max(g('load')):.2f}, wall {min(g('wall')):.0f} to {max(g('wall')):.0f} s, "
                       f"verdicts {sorted(set(g('verdict')))}, engine {sorted(set(g('engine')))}, java {sorted(set(g('java')))}, "
                       f"other containers seen: {', '.join(fr) if fr else 'none'}")
    return out


def boot(a, b, rng, n=10_000):
    ra = np.median(rng.choice(a, (n, len(a))), axis=1)
    rb = np.median(rng.choice(b, (n, len(b))), axis=1)
    return np.percentile(ra / rb, [2.5, 97.5])


def cost():
    print("## #9200 SparseScorerCost, before 1addb51950 vs after ad42f5f32e\n")
    ways = ["topK default", "topK serial", "window MaxScore", "cursor TAAT", "countDim walk", "array TAAT"]
    rng = np.random.default_rng(1)
    print("| JDK | way | metric | n before / after | before median (range) ms | after median (range) ms | before / after, ratio of medians | bootstrap 95% interval | Mann-Whitney U p |")
    print("|---|---|---|---|---|---|---|---|---|")
    extra = []
    for jdk in (25, 21):
        data = {}
        for arm in ("before", "after"):
            rows = []
            for p in kept("cost", "SparseScorerCost", arm, jdk):
                t = open(p).read()
                rec = {}
                for w in ways:
                    m = re.search(rf"^{re.escape(w)}\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", t, re.M)
                    rec[w] = tuple(map(float, m.groups())) if m else None
                rc = re.search(r"^recall@10: (.*)$", t, re.M)
                si = re.search(r"^same ids in the same order as topK serial: (.*)$", t, re.M)
                extra.append(f"- JDK {jdk} {arm} {os.path.basename(p)}: recall@10 {rc[1] if rc else None}; same ids as topK serial: {si[1] if si else None}")
                rows.append(rec)
            data[arm] = rows
        for w in ways:
            for k, metric in enumerate(("p50", "p99", "mean")):
                a = np.array([r[w][k] for r in data["before"] if r.get(w)])
                b = np.array([r[w][k] for r in data["after"] if r.get(w)])
                if len(a) == 0 or len(b) == 0:
                    continue
                lo, hi = boot(a, b, rng)
                p = mannwhitneyu(a, b, alternative="two-sided", method="auto").pvalue
                print(f"| {jdk} | {w} | {metric} | {len(a)} / {len(b)} | {np.median(a):.3f} ({a.min():.3f} to {a.max():.3f}) | "
                      f"{np.median(b):.3f} ({b.min():.3f} to {b.max():.3f}) | {np.median(a) / np.median(b):.3f} | [{lo:.3f}, {hi:.3f}] | {p:.2g} |")
    print()
    print("\n".join(extra))
    print()
    print("\n".join(conds_lines("cost", "SparseScorerCost")))
    print()


def miss(phase, cls):
    print(f"## {cls} ({phase})\n")
    print("| JDK | arm | run | documents committed | automatic flushes | recent: queries | recent: missed | old: queries | old: missed | other |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for jdk in (25, 21):
        for arm in ("before", "after"):
            for p in kept(phase, cls, arm, jdk):
                t = open(p).read()
                c = re.search(r"(?<![\d,])(\d[\d,]*) documents committed \(([\d,]+) postings, (\d+) automatic memtable flushes\)", t, re.M)
                r = re.search(r"^recent documents: ([\d,]+) queries, (\d+) did not find", t, re.M)
                o = re.search(r"^old documents:\s+([\d,]+) queries, (\d+) did not find", t, re.M)
                ci = re.search(r"^COMPACT INDEX runs: (\d+), durations ms \[(.*)\]", t, re.M)
                other = f"COMPACT INDEX x{ci[1]} ({ci[2]} ms)" if ci else ""
                print(f"| {jdk} | {arm} | {os.path.basename(p).split('-')[-1][:-4]} | {c[1] if c else '?'} | {c[3] if c else '?'} | "
                      f"{r[1] if r else '?'} | {r[2] if r else '?'} | {o[1] if o else '?'} | {o[2] if o else '?'} | {other} |")
    print()
    print("\n".join(conds_lines(phase, cls)))
    print()


def block():
    cls = "SparseQueryBlockedByCompaction"
    print(f"## #9210 {cls}\n")
    print("| JDK | arm | run | median before ms | D compaction ms | longest query on D during it ms | longest / compaction | longest / median | E compaction ms | longest query on D during E ms | longest / compaction (E) | longest / median (E) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for jdk in (25, 21):
        for arm in ("before", "after"):
            for p in kept("block", cls, arm, jdk):
                t = open(p).read()
                b = re.search(r"queries on D before any compaction: (\d+), median ([\d.]+) ms, max ([\d.]+) ms", t, re.M)
                d = re.search(r"^COMPACT INDEX on D .*?: compaction (\d+) ms; (\d+) queries overlapped it, the longest took ([\d.]+) ms", t, re.M)
                e = re.search(r"^COMPACT INDEX on E .*?: compaction (\d+) ms; (\d+) queries overlapped it, the longest took ([\d.]+) ms", t, re.M)
                if not (b and d and e):
                    print(f"| {jdk} | {arm} | {os.path.basename(p)} | parse failed |")
                    continue
                med = float(b[2])
                print(f"| {jdk} | {arm} | {os.path.basename(p).split('-')[-1][:-4]} | {med:.1f} | {d[1]} | {d[3]} ({d[2]} queries) | "
                      f"{float(d[3]) / float(d[1]):.3f} | {float(d[3]) / med:.0f}x | {e[1]} | {e[3]} ({e[2]} queries) | "
                      f"{float(e[3]) / float(e[1]):.3f} | {float(e[3]) / med:.0f}x |")
    print()
    print("\n".join(conds_lines("block", cls)))
    print()


if __name__ == "__main__":
    phases = sys.argv[1:] or ["cost", "miss", "misscmp", "block"]
    for ph in phases:
        if ph == "cost":
            cost()
        elif ph == "miss":
            miss("miss", "SparseQueryMissesFlushedDocs")
        elif ph == "misscmp":
            miss("misscmp", "SparseMissesDuringCompactIndex")
        elif ph == "block":
            block()
