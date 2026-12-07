"""timing_summary.py OUT: summary of the timing-only runs of profile_diff.sh (NOJFR=1 windows, SWEEP_SHAPE=1 sweep shape), read from OUT/win-{A,B}.K.log and OUT/sweep-{A,B}.K.log.
A is 26.10.2 (e5040d0339), B is main (888b83c926); every ratio is B/A, above 1 = main slower. Pooling: per window, the query-weighted mean over the recordings of an arm.
Exit 1 when neither kind of run is present or an arm has no run."""
import glob, re, statistics as st, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
def logs(kind, arm):
    fs = glob.glob(f"{OUT}/{kind}-{arm}.*.log")
    return {int(re.search(r"\.(\d+)\.log$", f).group(1)): open(f).read() for f in fs}
def rng(xs): return f"median {st.median(xs):.3f}, min {min(xs):.3f}, max {max(xs):.3f}" if xs else "n/a"
shown = False

# ---- windows
W = {a: logs("win", a) for a in "AB"}
if W["A"] or W["B"]:
    shown = True
    if not W["A"] or not W["B"]: print("timing_summary: windows present for one arm only", file=sys.stderr); sys.exit(1)
    def parse(t):
        w = {}
        for m in re.finditer(r"^WIN idx=(\d+) t0=(\d+) queries=(\d+) mean_ms=([\d.]+)", t, re.M): w[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), float(m.group(4)))
        f = re.search(r"^FIRST_MS ([\d.]+)", t, re.M)
        return w, float(f.group(1)) if f else None
    P = {a: {k: parse(t) for k, t in W[a].items()} for a in "AB"}
    def pooled(recs, lo, hi):
        q = s = 0
        for w, _ in recs:
            for idx, (t0, n, m) in w.items():
                if lo <= t0 < hi: q += n; s += n * m
        return (s / q, q) if q else (None, 0)
    allw = sorted(set.intersection(*[set(w) for a in "AB" for w, _ in P[a].values()]))
    print(f"WINDOWS (no warm-up excluded, from the first query on): recordings A {len(W['A'])}, B {len(W['B'])}; windows present in every recording: {len(allw)}")
    print(f"first query ms, A: {', '.join(f'{f:.1f}' for _, f in P['A'].values() if f)}   B: {', '.join(f'{f:.1f}' for _, f in P['B'].values() if f)}")
    print(f"\n{'start s':>8} {'A queries':>10} {'A mean ms':>10} {'B queries':>10} {'B mean ms':>10} {'B/A':>7}")
    for idx in allw:
        t0 = P["A"][min(P["A"])][0][idx][0]
        ma, qa = pooled(P["A"].values(), t0, t0 + 1); mb, qb = pooled(P["B"].values(), t0, t0 + 1)
        print(f"{t0:8d} {qa:10d} {ma:10.3f} {qb:10d} {mb:10.3f} {mb / ma:7.3f}")
    end = max(P["A"][min(P["A"])][0][i][0] for i in allw) + 1 if allw else 0
    print("\nRANGES (pooled mean ms per query; per-round = round k of B against round k of A, same index in the ABBA order)")
    print(f"{'range s':>10} {'A mean':>8} {'B mean':>8} {'B/A':>7}   per-round B/A")
    for lo, hi in [(0, 2), (0, 10), (10, 30), (30, end), (0, end)]:
        if hi <= lo: continue
        ma, _ = pooled(P["A"].values(), lo, hi); mb, _ = pooled(P["B"].values(), lo, hi)
        rr = []
        for k in sorted(set(P["A"]) & set(P["B"])):
            a, _ = pooled([P["A"][k]], lo, hi); b, _ = pooled([P["B"][k]], lo, hi)
            if a and b: rr.append(b / a)
        if ma and mb: print(f"{f'{lo}-{hi}':>10} {ma:8.3f} {mb:8.3f} {mb / ma:7.3f}   {rng(rr)}")
    print()

# ---- sweep shape
S = {a: logs("sweep", a) for a in "AB"}
if S["A"] or S["B"]:
    shown = True
    if not S["A"] or not S["B"]: print("timing_summary: sweep runs present for one arm only", file=sys.stderr); sys.exit(1)
    def sp(t):
        d = {}
        for m in re.finditer(r"^SWEEP name=(\w+) first_ms=([\d.]+) warm_ms=([\d.]+) ms=([\d.]+) runs=([\d.,]+)", t, re.M):
            d[m.group(1)] = dict(first=float(m.group(2)), warm=float(m.group(3)), ms=float(m.group(4)), runs=[float(x) for x in m.group(5).split(",")])
        return d
    D = {a: {k: sp(t) for k, t in S[a].items()} for a in "AB"}
    print(f"SWEEP SHAPE (GavLsqbShape no-view timing: baseline count, warm-up count, median of 7 timed runs, fresh JVM per run): JVMs A {len(D['A'])}, B {len(D['B'])}")
    print(f"{'query':>11} {'A median of medians':>20} {'B median of medians':>20} {'B/A':>7}   per-round B/A (round k of B against round k of A)")
    for name in ("knows2", "tagcreator", "replyknows"):
        a = [d[name]["ms"] for d in D["A"].values() if name in d]; b = [d[name]["ms"] for d in D["B"].values() if name in d]
        rr = [D["B"][k][name]["ms"] / D["A"][k][name]["ms"] for k in sorted(set(D["A"]) & set(D["B"]))]
        print(f"{name:>11} {st.median(a):20.3f} {st.median(b):20.3f} {st.median(b) / st.median(a):7.3f}   {rng(rr)}")
    print("\nreplyknows per JVM, ms (the figure of the sweep is `ms`; first and warm are the two untimed counts before the 7 timed runs)")
    for arm in "AB":
        for k in sorted(D[arm]):
            d = D[arm][k]["replyknows"]; print(f"  {arm}.{k}: first {d['first']:.2f}  warm {d['warm']:.2f}  runs {' '.join(f'{x:.2f}' for x in d['runs'])}  median {d['ms']:.2f}")
    print("\nreplyknows by position, median over the JVMs of an arm (ms): where in the sequence the difference sits")
    print(f"{'position':>10} {'A':>8} {'B':>8} {'B/A':>7}")
    pos = [("first", lambda d: d["first"]), ("warm", lambda d: d["warm"])] + [(f"run {i + 1}", (lambda i: lambda d: d["runs"][i])(i)) for i in range(7)]
    for lab, fn in pos:
        a = st.median(fn(d["replyknows"]) for d in D["A"].values()); b = st.median(fn(d["replyknows"]) for d in D["B"].values())
        print(f"{lab:>10} {a:8.2f} {b:8.2f} {b / a:7.3f}")
if not shown: print("timing_summary: no win-*.log or sweep-*.log in " + OUT, file=sys.stderr); sys.exit(1)
