#!/usr/bin/env python3
"""Desk audit, TPC-H: are the October answers the right answers?

For each published scale (tpch1, tpch10) this computes the lane's five
analytical queries with DuckDB 1.5.4 straight from the dbgen parquet (DECIMAL
amounts, DATE dates: the source types, NOT the lane's double/ISO-string
projection), digests them with the lane's own declarations
(l1_tpc.OLAP_DIGEST, bench_common.result_digest) and compares the digest with
every October row's recorded res_<q>_digest. Equal digests mean every engine
that agreed in October holds the generator's answer at six significant
digits (counts exact).

Independently, the TPC-H spec texts of Q1 and Q6 at their default substitution
parameters run on the same parquet and are compared, cell by cell at full
precision, with DuckDB's bundled official answers (tpch_answers(), SF1 only;
there is no official SF10 answer set).

    taskset -c 6-7 uv run --with duckdb==1.5.4 --with pyarrow --with pandas \
        python tpch_reference.py
"""
import json
import os
import sys
from decimal import Decimal

REPO = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
EXP = os.path.join(REPO, "benchmarks/experiments")
sys.path.insert(0, EXP)
import bench_common  # noqa: E402
import l1_tpc  # noqa: E402

import duckdb  # noqa: E402

DATA = os.path.expanduser("~/bench-data/tpch")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "tpch_reference.json")

SPEC_Q1 = """
SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty,
 sum(l_extendedprice) AS sum_base_price,
 sum(l_extendedprice * (1 - l_discount)) AS sum_disc_price,
 sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) AS sum_charge,
 avg(l_quantity) AS avg_qty, avg(l_extendedprice) AS avg_price,
 avg(l_discount) AS avg_disc, count(*) AS count_order
FROM lineitem WHERE l_shipdate <= DATE '1998-12-01' - INTERVAL 90 DAY
GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus"""
SPEC_Q6 = """
SELECT sum(l_extendedprice * l_discount) AS revenue FROM lineitem
WHERE l_shipdate >= DATE '1994-01-01' AND l_shipdate < DATE '1994-01-01' + INTERVAL 1 YEAR
  AND l_discount BETWEEN 0.06 - 0.01 AND 0.06 + 0.01 AND l_quantity < 24"""


def october_digests():
    got = {}
    for line in open(os.path.join(EXP, "results/runs.jsonl")):
        r = json.loads(line)
        if r.get("instrument") != "2026-10" or r.get("lane") != "l1tpc" or r.get("workload") != "olap":
            continue
        for q in l1_tpc.OLAP_QUERIES:
            d = r.get(f"res_{q}_digest")
            if d:
                got.setdefault((r["scale"], q), {}).setdefault(d, set()).add(r["backend"])
    return got


def main():
    oct_ = october_digests()
    report = {"engine": "duckdb " + duckdb.__version__, "scales": {}}
    cx = duckdb.connect()
    cx.execute("SET threads=2; SET memory_limit='3GB'")
    cx.execute("INSTALL tpch; LOAD tpch")
    for scale, sf in (("tpch1", "1"), ("tpch10", "10")):
        cx.execute(f"CREATE OR REPLACE VIEW lineitem AS SELECT * FROM read_parquet('{DATA}/sf{sf}_lineitem.parquet')")
        rep = {"n_lineitem": cx.execute("SELECT count(*) FROM lineitem").fetchone()[0], "queries": {}}
        for q in l1_tpc.OLAP_QUERIES:
            rows = cx.execute(l1_tpc.DUCK_OLAP[q]).fetchall()
            d = bench_common.result_digest(rows, **l1_tpc.OLAP_DIGEST[q])
            oct_d = oct_.get((scale, q), {})
            rep["queries"][q] = {
                "reference_digest": d["digest"], "reference_n": d["n"], "reference_sample": d["sample"],
                "october_digests": {k: sorted(v) for k, v in oct_d.items()},
                "match": list(oct_d) == [d["digest"]],
                "rows_full": [[str(x) for x in row] for row in rows][:100],
            }
        # TPC-H spec Q1/Q6 vs the official answers (SF1 only)
        q1 = cx.execute(SPEC_Q1).fetchall()
        q6 = cx.execute(SPEC_Q6).fetchall()
        rep["spec_q1"] = [[str(x) for x in r] for r in q1]
        rep["spec_q6"] = [[str(x) for x in r] for r in q6]
        if sf in ("1",):
            ans = {}
            for qn in (1, 6):
                a = cx.execute(f"SELECT answer FROM tpch_answers() WHERE query_nr={qn} AND scale_factor={sf}").fetchone()[0]
                lines = [ln.split("|") for ln in a.strip().splitlines()]
                ans[qn] = lines[1:]
            def cmp(mine, off):
                bad = []
                for r_m, r_o in zip(mine, off):
                    for a, b in zip(r_m, r_o):
                        try:
                            ok = abs(Decimal(a) - Decimal(b)) <= Decimal("0.01") * max(Decimal(1), abs(Decimal(b))) * Decimal("1e-9") + Decimal("0.005")
                        except Exception:
                            ok = a == b
                        if not ok:
                            bad.append((a, b))
                return {"rows_mine": len(mine), "rows_official": len(off), "mismatches": bad}
            rep["official_q1"] = cmp(rep["spec_q1"], ans[1])
            rep["official_q6"] = cmp(rep["spec_q6"], ans[6])
            rep["official_q1_text"] = ans[1]
            rep["official_q6_text"] = ans[6]
        report["scales"][scale] = rep
        print(scale, {q: (v["match"], v["reference_digest"], list(v["october_digests"])) for q, v in rep["queries"].items()})
        if "official_q1" in rep:
            print("  official Q1 mismatches:", rep["official_q1"]["mismatches"], "Q6:", rep["official_q6"]["mismatches"])
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
