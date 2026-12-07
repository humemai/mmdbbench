#!/usr/bin/env python3
"""offline.py AB_DIR: read-only look at the sweep's raw gav runs: every timed number, arm medians, per-pair ratios by arm order."""
import glob, json, os, re, statistics as st, sys

ab = sys.argv[1]


def load(setdir, ext):
    runs = {}
    for p in glob.glob(os.path.join(ab, setdir, "*." + ext)):
        arm, k = os.path.basename(p).rsplit(".", 2)[:2]
        runs[(arm, int(k))] = open(p, errors="replace").read()
    return runs


def figures_plan(text):
    d = {}
    db = None
    for l in text.splitlines():
        if not l.startswith("RESULT"):
            continue
        m = re.match(r"RESULT (query during rebuild|query only after READY): view READY, 3 warm runs ([\d ]+) ms", l)
        if m:
            db = "early" if "during" in m.group(1) else "late"
            for i, v in enumerate(m.group(2).split()):
                d[(db, "warm", i)] = float(v)
            continue
        m = re.match(r"RESULT\s+right after a write \(status (\w+)\): ([\d ]+) ms", l)
        if m:
            for i, v in enumerate(m.group(2).split()):
                d[(db, "stale", i)] = float(v)
            continue
        m = re.match(r"RESULT\s+after READY again: ([\d ]+) ms", l)
        if m:
            for i, v in enumerate(m.group(1).split()):
                d[(db, "after", i)] = float(v)
    return d


def figures_life(text):
    d = {}
    for l in text.splitlines():
        m = re.match(r"RESULT (\w+)\s+(.+?)\s+status at check (\w+)\s+READY after\s+([\d.]+) ms \| answer \S+ \| first\s+([\d.]+) ms, second\s+([\d.]+) ms", l)
        if m:
            mode, step = m.group(1), m.group(2).strip()
            d[(mode, step, "first")] = float(m.group(5))
            d[(mode, step, "second")] = float(m.group(6))
    return d


for setdir, fn, ext in (("gavplancache-jdk25", figures_plan, "orig"), ("gavlifecycle-jdk25", figures_life, "txt")):
    runs = {k: fn(v) for k, v in load(setdir, ext).items()}
    rounds = sorted({k for _, k in runs if k > 0 and ("old", k) in runs and ("new", k) in runs})
    keys = list(runs[("old", 1)].keys())
    print(f"##### {setdir}: rounds used {rounds} (round 0 dropped; no pair dropped for temperature here)")
    print(f"{'figure':52s} {'A med':>8s} {'B med':>8s} {'medR':>6s} {'B>A':>5s} {'AfirstR':>8s} {'BfirstR':>8s}  per-pair B/A")
    for key in keys:
        a = [runs[("old", k)].get(key) for k in rounds]
        b = [runs[("new", k)].get(key) for k in rounds]
        pr = [(k, y / x) for k, x, y in zip(rounds, a, b) if x and y]
        ev = [r for k, r in pr if k % 2 == 0]
        od = [r for k, r in pr if k % 2 == 1]
        a = [x for x in a if x]; b = [x for x in b if x]
        print(f"{' '.join(map(str, key)):52s} {st.median(a):8.1f} {st.median(b):8.1f} {st.median([r for _, r in pr]):6.3f} {sum(r > 1 for _, r in pr):2d}/{len(pr):<2d} {st.median(ev):8.3f} {st.median(od):8.3f}  " + " ".join(f"{r:.2f}" for _, r in pr))
    if setdir.startswith("gavplancache"):
        print("--- per run: median of positions 1..5 'after READY again' (late and early database), all rounds incl. 0")
        for arm in ("old", "new"):
            for db in ("early", "late"):
                v = [st.median([runs[(arm, k)][(db, "after", i)] for i in range(1, 6)]) for k in sorted(k for x, k in runs if x == arm)]
                print(f"{arm} {db:5s} " + " ".join(f"{x:.0f}" for x in v))
