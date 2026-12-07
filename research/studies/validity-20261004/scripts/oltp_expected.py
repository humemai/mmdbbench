#!/usr/bin/env python3
"""Desk audit, document OLTP: the post-state every engine SHOULD hold, from first principles.

The lane digests a read-back of the order and CRUD tables after each phase,
and equivalence_check proves the engines agree. This replays the lane's own
random stream (l1_tpc.SEED, the same draw order as l1_tpc.main) without any
database and digests the state the operations imply: new-order inserts
(okey i, pkey keys[r], qty 1, paid 0), payment sets paid=1 on the drawn
orders, CRUD inserts (ckey i, pkey, qty 1), reads return those rows, updates
set qty 2, deletes leave nothing. A match with October's digest means the
agreed answer is the intended answer, not only a shared one.

The part keys come from the parquet's row order (load_part), so a laptop file
written by a different parallel COPY can order them differently from mini's;
a mismatch is checked against that before anything else.
"""
import json
import os
import random
import sys

REPO = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
EXP = os.path.join(REPO, "benchmarks/experiments")
sys.path.insert(0, EXP)
import bench_common  # noqa: E402
import l1_tpc  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

DATA = os.path.expanduser("~/bench-data/tpch")


def expected(sf):
    part = pq.read_table(os.path.join(DATA, f"sf{sf}_part.parquet"), columns=["p_partkey"]).to_pandas()
    keys = part["p_partkey"].tolist()
    if os.environ.get("SORT_PART") == sf:
        # mini's sf10_part.parquet is in key order; the laptop's parallel COPY is not
        keys = sorted(keys)
    rng = random.Random(l1_tpc.SEED)
    orders = {}
    for i in range(l1_tpc.OLTP_OPS):
        k = keys[rng.randrange(len(keys))]
        orders[i] = [i, int(k), 1, 0]
    st_new = [tuple(v) for v in orders.values()]
    paid = set()
    for _ in range(l1_tpc.OLTP_OPS):
        okey = rng.randrange(l1_tpc.OLTP_OPS)
        if okey in orders:
            orders[okey][3] = 1
            paid.add(okey)
    st_pay = [tuple(v) for v in orders.values()]
    crud_pkeys = [int(keys[rng.randrange(len(keys))]) for _ in range(l1_tpc.CRUD_OPS)]
    crud = [(i, crud_pkeys[i], 1) for i in range(l1_tpc.CRUD_OPS)]
    crud2 = [(i, crud_pkeys[i], 2) for i in range(l1_tpc.CRUD_OPS)]
    d = lambda rows, kw: bench_common.result_digest(rows, **kw)
    return {
        "neworder": d(st_new, l1_tpc.OLTP_STATE_DIGEST),
        "payment": d(st_pay, l1_tpc.OLTP_STATE_DIGEST),
        "crud_insert": d(crud, l1_tpc.CRUD_DIGEST),
        "crud_read": d(crud, l1_tpc.CRUD_READ_DIGEST),
        "crud_update": d(crud2, l1_tpc.CRUD_DIGEST),
        "crud_delete": d([], l1_tpc.CRUD_DIGEST),
        "_paid_distinct": len(paid),
        "_part_first_keys": keys[:5],
        "_part_sorted": keys == sorted(keys),
    }


def main():
    oct_ = {}
    for line in open(os.path.join(EXP, "results/runs.jsonl")):
        r = json.loads(line)
        if r.get("instrument") != "2026-10" or r.get("lane") != "l1tpc" or r.get("workload") != "oltp":
            continue
        for q in ("neworder", "payment", "crud_insert", "crud_read", "crud_update", "crud_delete"):
            if r.get(f"res_{q}_digest"):
                oct_.setdefault((r["scale"], q), set()).add(r[f"res_{q}_digest"])
    out = {}
    for scale, sf in (("tpch1", "1"), ("tpch10", "10")):
        e = expected(sf)
        out[scale] = {}
        for q, v in e.items():
            if q.startswith("_"):
                out[scale][q] = v
                continue
            out[scale][q] = {"expected": v["digest"], "sample": v["sample"], "october": sorted(oct_.get((scale, q), [])),
                             "match": sorted(oct_.get((scale, q), [])) == [v["digest"]]}
        print(scale, {q: (v["match"] if isinstance(v, dict) else v) for q, v in out[scale].items()})
    tag = ("_sorted" + os.environ["SORT_PART"]) if os.environ.get("SORT_PART") else ""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", f"oltp_expected{tag}.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
