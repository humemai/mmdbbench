#!/usr/bin/env python3
"""ArcadeDB's answers to the lane's Q1 and Q6 at SF0.1 (from tpc_diff_sf01_<arm>.json) against
DuckDB's bundled official TPC-H answers for SF0.1, column by column (relative tolerance 1e-9)."""
import json, os, sys
import duckdb
N = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")
cx = duckdb.connect(); cx.execute("INSTALL tpch; LOAD tpch")
def ans(q):
    a = cx.execute(f"SELECT answer FROM tpch_answers() WHERE query_nr={q} AND scale_factor=0.1").fetchone()[0]
    ls = [l.split("|") for l in a.strip().splitlines()]
    return [dict(zip(ls[0], r)) for r in ls[1:]]
q1, q6 = ans(1), ans(6)
res = {}
for arm in ("pin", "new"):
    d = json.load(open(os.path.join(N, f"tpc_diff_sf01_{arm}.json")))
    a1 = d["variants"]["q1"]["arcade"]; a6 = d["variants"]["q6"]["arcade"]
    bad = []
    for o, m in zip(q1, a1):
        for oc, mc in (("l_returnflag", "l_returnflag"), ("l_linestatus", "l_linestatus"), ("sum_qty", "sum_qty"),
                       ("sum_base_price", "sum_base"), ("sum_disc_price", "sum_disc"), ("avg_qty", "avg_qty"), ("count_order", "n")):
            ov, mv = o[oc], m[mc]
            try:
                ok = abs(float(ov) - float(mv)) <= 1e-9 * max(1.0, abs(float(ov))) + 0.005
            except ValueError:
                ok = ov == mv
            if not ok: bad.append((oc, ov, mv))
    r6 = float(q6[0]["revenue"]); m6 = float(a6[0]["revenue"])
    res[arm] = {"engine": d["engine"], "q1_rows": (len(q1), len(a1)), "q1_mismatches": bad,
                "q6": (q6[0]["revenue"], m6, abs(r6 - m6) <= 0.005 + 1e-9 * r6)}
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(N, "tpc_official_sf01.json"), "w"), indent=1)
