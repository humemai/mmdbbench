"""pool.py: per-run stale values with GC counts (all stale A/B/bisect runs); per-pair ratios against A, pooled and split by GC mode."""
import glob, os, re, statistics as st
runs = []
for d in ("ab-stale-jdk25", "bisect-stale-jdk25"):
    for p in glob.glob(d + "/*.txt"):
        arm, k = os.path.basename(p)[:-4].rsplit(".", 1)
        t = open(p).read()
        sec = float(re.search(r"stale-second median ([\d.]+)", t).group(1))
        std = float(re.search(r"stale-steady-median\S* median ([\d.]+)", t).group(1))
        gc = int(re.search(r"gc collections (\d+) gc millis (\d+)", t).group(1))
        gcm = int(re.search(r"gc collections (\d+) gc millis (\d+)", t).group(2))
        runs.append((d, arm, int(k), sec, std, gc, gcm))
arms = ["A", "m320", "m320=", "P", "F", "m900", "B"]
names = sorted({r[1] for r in runs}, key=lambda a: ("A m3 P F m9 B".find(a[:2]), a))
print("arm runs | steady median, all rounds>0 | by GC mode: low (<300 collections) n/median, high n/median")
for a in names:
    for d in ("ab-stale-jdk25", "bisect-stale-jdk25"):
        v = [r for r in runs if r[1] == a and r[0] == d and r[2] > 0]
        if not v: continue
        lo = [r[4] for r in v if r[5] < 300]; hi = [r[4] for r in v if r[5] >= 300]
        f = lambda x: f"{len(x)}/{st.median(x):.0f}" if x else "0/-"
        print(f"{a:5s} {d:20s} n={len(v)} all {st.median([r[4] for r in v]):.0f} second {st.median([r[3] for r in v]):.0f} | low {f(lo)} high {f(hi)} | gc ms median {st.median([r[6] for r in v]):.0f}")
for idx, label in ((3, "second"), (4, "steady")):
    pr = []
    for d in ("ab-stale-jdk25", "bisect-stale-jdk25"):
        m = {(r[1], r[2]): r for r in runs if r[0] == d}
        pr += [m[("B", k)][idx] / m[("A", k)][idx] for k in range(1, 12) if ("A", k) in m and ("B", k) in m]
    print(f"pooled B/A over both stale experiments, {label}: pairs {len(pr)} median {st.median(pr):.3f} B slower in {sum(x > 1 for x in pr)} (no temperature filter)")
