"""Analyzer of concurrency-ladder-20261204: reads rows.jsonl, prints one table per host, workload and sweep, and the largest k per slowdown bound.

Usage: uv run --no-project --python 3.12 python analyze.py OUT/rows.jsonl [more rows files]
Standard library only.
"""
import json
import statistics as st
import sys

BOUNDS = (5, 10, 20)
UNIT = {"w1": ("ops/s", 1.0), "w2": ("GB/s", 1e-9), "w3": ("queries/s", 1.0), "w4": ("commits/s", 1.0)}
NAMES = {"w1": "W1 SQLite in memory (CPU and L2 bound)", "w2": "W2 streaming sum (memory-bandwidth bound)", "w3": "W3 top-10 dot-product search (mixed)",
         "w4": "W4 fsync'd appends (disk-write bound, reported separately: io lock rule)"}
BANNER = """SCREENING STUDY, NOT A BENCHMARK RESULT. It says how many copies of one timed job can share a host before each copy slows down, on this host,
on this day, with these four small programs. It is not a measurement of any database, and no figure here goes into a page, a paper or a comparison.
Slowdown = 1 - (median per-copy throughput at k) / (median per-copy throughput at k=1 of the same sweep), median of the runs (min and max in brackets)."""


def med(v):
    v = [x for x in v if x is not None]
    return st.median(v) if v else None


def fmt(x, nd=1):
    return "-" if x is None else f"{x:.{nd}f}"


def per_run(r):
    """(median per-copy throughput, slowest copy's throughput, median per-copy p99, median per-copy p50) of one run row."""
    c = r["copies"]
    tp = [x["units_per_s"] for x in c]
    return med(tp), min(tp), med([x["p99_us"] for x in c]), med([x["p50_us"] for x in c])


def largest(ks, slow_by_k, bound):
    """Largest k such that it and every smaller k of the ladder have median slowdown at most `bound` percent."""
    best = None
    for k in ks:
        s = slow_by_k.get(k)
        if s is None or s > bound:
            break
        best = k
    return best


def table(host, w, sweep, rows, out):
    by_k = {}
    for r in rows:
        by_k.setdefault(r["k"], []).append(r)
    ks = sorted(by_k)
    if 1 not in by_k:
        out.append(f"  (no k=1 runs: no baseline for {host} {w} {sweep})")
        return
    scale = UNIT[w][1]
    base = [per_run(r) for r in by_k[1]]
    b_tp, b_worst, b_p99, b_p50 = (med([x[i] for x in base]) for i in range(4))
    out.append(f"{host}  {NAMES[w]}  sweep {sweep}   [{UNIT[w][0]} per copy; baseline k=1: {fmt(b_tp * scale, 3)}, p50 {fmt(b_p50, 1)} us, p99 {fmt(b_p99, 1)} us]")
    out.append(f"  {'k':>3} {'runs':>4} {'tput/copy':>11} {'slowdown % med [min,max]':>26} {'slowest copy %':>14} {'p50 ratio':>9} {'p99 ratio':>9} {'temp max C':>10} {'freq MHz':>9} {'gate':>5}")
    slow_med, slow_worst = {}, {}
    for k in ks:
        rs = by_k[k]
        pr = [per_run(r) for r in rs]
        sl = [100.0 * (1 - x[0] / b_tp) for x in pr]
        slw = [100.0 * (1 - x[1] / b_tp) for x in pr]
        slow_med[k] = st.median(sl)
        slow_worst[k] = st.median(slw)
        p99r = med([x[2] / b_p99 for x in pr if x[2] is not None and b_p99])
        p50r = med([x[3] / b_p50 for x in pr if x[3] is not None and b_p50])
        tmax = med([r.get("temp_max_c") for r in rs])
        fq = med([r.get("freq_mean_mhz") for r in rs])
        gate = f"{sum(1 for r in rs if r.get('gate_ok'))}/{len(rs)}"
        out.append(f"  {k:>3} {len(rs):>4} {fmt(med([x[0] for x in pr]) * scale, 3):>11} {fmt(slow_med[k]):>7} [{fmt(min(sl))},{fmt(max(sl))}]".ljust(56)
                   + f" {fmt(slow_worst[k]):>14} {fmt(p50r, 2):>9} {fmt(p99r, 2):>9} {fmt(tmax):>10} {fmt(fq, 0):>9} {gate:>5}")
    for label, d in (("median copy", slow_med), ("slowest copy", slow_worst)):
        parts = []
        for b in BOUNDS:
            k = largest(ks, d, b)
            parts.append(f"<= {b}%: k={k if k is not None else 'none'}")
        out.append(f"  largest k ({label}): " + ", ".join(parts))
    out.append("")


def main(paths):
    rows = []
    for p in paths:
        with open(p) as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    r = json.loads(ln)
                    if r.get("ok"):
                        rows.append(r)
    out = [BANNER, ""]
    if not rows:
        out.append("no finished runs in the rows file")
        print("\n".join(out))
        return 1
    groups = {}
    for r in rows:
        groups.setdefault((r["host"], r["phase"], r["workload"], r["sweep"]), []).append(r)
    scales = sorted({r["scale"] for r in rows})
    out.append(f"rows: {len(rows)} finished runs, scale {', '.join(scales)}" + ("  (SMOKE: tiny data and clock, proves the kit runs, the numbers mean nothing)" if "smoke" in scales else ""))
    ng = sum(1 for r in rows if not r.get("gate_ok"))
    out.append(f"cool-down gate not reached (temperature stayed above the threshold for the cap) in {ng} of {len(rows)} runs; the 'gate' column is reached/runs.")
    th = [r.get("pkg_throttle_delta") for r in rows if r.get("pkg_throttle_delta")]
    out.append(f"runs with a package throttle counter increase during the run: {len(th)} of {len(rows)}")
    out.append("")
    for key in sorted(groups):
        host, phase, w, sweep = key
        table(host if phase != "ladder-e" else f"{host} E-cores", w, sweep, groups[key], out)
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1:]))
