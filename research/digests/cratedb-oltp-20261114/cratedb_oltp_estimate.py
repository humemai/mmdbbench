#!/usr/bin/env python3
"""Hours for the CrateDB OLTP rerun, from LOGGED durations of the kept rows only (no assumption except the two named below). Usage: cratedb_oltp_estimate.py ROWS.jsonl [reps]

Rows: runs_page_e85469273_2611.jsonl, l1tpc fields (copy: l1tpc_rows_kept-20261114.jsonl). A cell is build_s + connect_s + close_s + the OLTP phase + a fixed container/start allowance.
 * build_s, connect_s, close_s: the median of CrateDB's own analytics rows at that size (the same load runs in the oltp cell; a strict cell loads again).
 * OLTP phase: the other SQL engines' `oltp_warmup_s` (2,000 untimed operations of each of the six kinds = 12,000) times 1.5 (the timed phase adds 6,000 operations). CrateDB runs
   the four single-record kinds only, 8,000 of the 12,000 warm-up operations, and the same share of the timed ones. LOW: PostgreSQL's phase times 2/3 (the fastest wire engine),
   HIGH: ArangoDB's phase in full (the slowest), MID: the median over the SQL engines with a server. Strict uses the strict rows.
 * ASSUMED, named: 120 s per cell for the container start and ready wait; the temperature gate adds up to 900 s per cell (printed apart, worst case).
"""
import json
import statistics
import sys

rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
START_S, GATE_S = 120, 900
SERVERS = ("postgres", "postgres_tuned", "mongodb", "arangodb_tpc", "surrealdb_tpc_server")


def med(xs):
    return statistics.median(xs) if xs else None


tot = {"low": 0.0, "mid": 0.0, "high": 0.0}
cells = 0
print("%-7s %-7s %9s %9s %9s %9s | %8s %8s %8s" % ("size", "class", "build_s", "conn+close", "start", "(crate)", "low s", "mid s", "high s"))
for scale in ("tpch1", "tpch10"):
    crate = [r for r in rows if r["backend"] == "cratedb_tpc" and r["scale"] == scale and r["workload"] == "olap" and r["rc"] == 0]
    build, cc = med([r["build_s"] for r in crate]), med([(r.get("connect_s") or 0) + (r.get("close_s") or 0) for r in crate])
    for cls in ("relaxed", "strict"):
        ph = {}
        for be in SERVERS:
            w = [r["oltp_warmup_s"] for r in rows if r["backend"] == be and r["scale"] == scale and r["workload"] == "oltp" and r["durability_class"] == cls and r["rc"] == 0 and r.get("oltp_warmup_s") is not None]
            if w:
                ph[be] = 1.5 * med(w)
        low, high, mid = ph["postgres"] * 2 / 3, ph["arangodb_tpc"], med(list(ph.values()))
        fixed = build + cc + START_S
        for k, v in (("low", low), ("mid", mid), ("high", high)):
            tot[k] += (fixed + v) * reps
        cells += reps
        print("%-7s %-7s %9.1f %9.1f %9d %9s | %8.0f %8.0f %8.0f" % (scale, cls, build, cc, START_S, "n=%d" % len(crate), fixed + low, fixed + mid, fixed + high))
print("cells: %d (2 sizes x 2 classes x %d reps); hours: low %.2f, mid %.2f, high %.2f; temperature gate worst case adds %.2f h" % (cells, reps, tot["low"] / 3600, tot["mid"] / 3600, tot["high"] / 3600, cells * GATE_S / 3600))
rel = sum(1 for _ in ())  # keep the script's output free of anything but the table and the total line
