"""Summaries over out/*.txt: per arm the median of the per-run medians with min-max across runs; official vs main ratios per pair."""
import re, glob, statistics as st, sys
def parse(f):
    d = {}
    for l in open(f):
        m = re.match(r"RESULT (\S+)\s+([\d.]+) \(\d+-\d+\)\s+([\d.]+) \(\d+-\d+\)\s+([\d.]+) \(\d+-\d+\)\s+\|\s+([\d.]+) \(\d+-\d+\)\s+([\d.]+) \(", l)
        if m:
            d[m[1]] = tuple(float(x) for x in m.groups()[1:])  # wall, thrCPU, procCPU, cmt wall, cmt CPU
    return d
def agg(v): return "%.1f (%.1f-%.1f)" % (st.median(v), min(v), max(v))
names = ["wall", "thrCPU", "procCPU", "cmt wall", "cmt CPU"]
for jdk in (25, 21):
    for lib in ("official", "main"):
        runs = [parse(f) for f in sorted(glob.glob(f"out/ab-{lib}-jdk{jdk}-*.txt"))]
        if not runs: continue
        print(f"== {lib} JDK{jdk}: {len(runs)} JVMs; median of run medians (min-max across JVMs), us per transaction")
        for arm in runs[0]:
            print("  %-6s" % arm, " | ".join("%s %s" % (n, agg([r[arm][i] for r in runs])) for i, n in enumerate(names) if i in (0, 1, 3, 4)))
    po = [parse(f"out/ab-official-jdk{jdk}-{i}.txt") for i in range(1, 8)]
    pm = [parse(f"out/ab-main-jdk{jdk}-{i}.txt") for i in range(1, 8)]
    if po and pm and po[0] and pm[0]:
        print(f"-- main / official per pair, JDK{jdk}")
        for arm in po[0]:
            for i, n in ((0, "wall"), (1, "thrCPU"), (4, "cmt CPU")):
                q = [m[arm][i] / o[arm][i] for o, m in zip(po, pm) if arm in o and arm in m and o[arm][i] > 0]
                if q: print("  %-6s %-8s ratio %.3f (%.3f-%.3f) n=%d" % (arm, n, st.median(q), min(q), max(q), len(q)))
