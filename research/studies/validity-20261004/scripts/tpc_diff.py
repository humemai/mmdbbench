#!/usr/bin/env python3
"""Part 2, documents lane: the benchmark's own query shapes with parameters varied, ArcadeDB vs SQLite.

Runs INSIDE an ArcadeDB bindings image (refresh-arcadedb:pin or :new), with the
lane's own module (l1_tpc.py from a `git archive HEAD` copy mounted at /work):
both engines are loaded by the lane's adapters (ArcadeTPC.build: insert_many in
10,000-row batches plus the l_shipdate index; SQLiteTPC.build: executemany, no
shipdate index) from the same parquet, through the same LineItems stream and
_prepare coercions, and every query goes through the adapters' own olap() by
registering the variant text under a new key in ARCADE_OLAP / SQLITE_OLAP.
Answers are compared with the lane's digest (bench_common.result_digest with
the published query's declaration) and kept as native values.

Then the transactional half: new-order, payment, and the four CRUD operations
through both adapters on the same key sequence, and the state the published
digest does NOT read (Part.stock after new-order, the Payment rows) read back.

    env BENCH_TPC_DATA=/data/tpch BENCH_TPC_SF=0.1 ARCADEDB_HEAP=2g
    python /scripts/tpc_diff.py /out/tpc_diff_<arm>.json
"""
import json
import os
import random
import sys
import time

sys.path.insert(0, "/work")
import bench_common  # noqa: E402
import l1_tpc  # noqa: E402

OUT = sys.argv[1]
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def native(rows):
    out = []
    for r in rows or []:
        if hasattr(r, "keys"):
            out.append({k: (v if isinstance(v, (int, float, str, type(None))) else str(v)) for k, v in dict(r).items()})
        else:
            out.append([v if isinstance(v, (int, float, str, type(None))) else str(v) for v in r])
    return out


def engine_stamp():
    import jpype
    C = jpype.JClass("com.arcadedb.Constants")
    return str(C.getVersion())


def variants():
    V = {}
    D = l1_tpc.OLAP_DIGEST
    # Q1: the shipdate cutoff across the data's first and last days and the published value
    for d in ["1992-01-01", "1992-01-02", "1992-01-03", "1995-06-17", "1998-08-03",
              "1998-09-02", "1998-11-30", "1998-12-01", "1998-12-02"]:
        V[f"q1_le_{d}"] = (l1_tpc.Q1_ARCADE.replace("'1998-09-02'", f"'{d}'"),
                           l1_tpc.Q1_SQLITE.replace("'1998-09-02'", f"'{d}'"), D["q1"])
        V[f"q1_lt_{d}"] = (l1_tpc.Q1_ARCADE.replace("<= '1998-09-02'", f"< '{d}'"),
                           l1_tpc.Q1_SQLITE.replace("<= '1998-09-02'", f"< '{d}'"), D["q1"])
    V["q1_desc"] = (l1_tpc.Q1_ARCADE.replace("ORDER BY l_returnflag, l_linestatus", "ORDER BY l_returnflag DESC, l_linestatus DESC"),
                    l1_tpc.Q1_SQLITE.replace("ORDER BY l_returnflag, l_linestatus", "ORDER BY l_returnflag DESC, l_linestatus DESC"),
                    dict(D["q1"], order_matters=True))
    V["q1_limit2"] = (l1_tpc.Q1_ARCADE + " LIMIT 2", l1_tpc.Q1_SQLITE.rstrip() + " LIMIT 2",
                      dict(D["q1"], order_matters=True))
    # Q6: every year, discount centre, and quantity bound, in the lane's BETWEEN form
    for y in range(1992, 1999):
        for c in (0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09):
            for q in (24, 25):
                lo, hi = f"{c - 0.01:.2f}", f"{c + 0.01:.2f}"
                # placeholders first: replacing 1994 by 1995 and then 1995 by 1996 would move both bounds
                a = l1_tpc.Q6_ARCADE.replace("'1994-01-01'", "'@LO@'").replace("'1995-01-01'", "'@HI@'") \
                    .replace("@LO@", f"{y}-01-01").replace("@HI@", f"{y + 1}-01-01") \
                    .replace("BETWEEN 0.05 AND 0.07", f"BETWEEN {lo} AND {hi}").replace("l_quantity < 24", f"l_quantity < {q}")
                s = l1_tpc.Q6_SQLITE.replace("'1994-01-01'", "'@LO@'").replace("'1995-01-01'", "'@HI@'") \
                    .replace("@LO@", f"{y}-01-01").replace("@HI@", f"{y + 1}-01-01") \
                    .replace("BETWEEN 0.05 AND 0.07", f"BETWEEN {lo} AND {hi}").replace("l_quantity < 24", f"l_quantity < {q}")
                V[f"q6_{y}_{c:.2f}_{q}"] = (a, s, D["q6"])
    # Q6 in the >= / <= form the lane abandoned (F42), and equality/IN on the discount
    for c in (0.03, 0.06, 0.09):
        lo, hi = f"{c - 0.01:.2f}", f"{c + 0.01:.2f}"
        V[f"q6ge_{c:.2f}"] = (l1_tpc.Q6_ARCADE.replace("BETWEEN 0.05 AND 0.07", f">= {lo} AND l_discount <= {hi}"),
                              l1_tpc.Q6_SQLITE.replace("BETWEEN 0.05 AND 0.07", f">= {lo} AND l_discount <= {hi}"), D["q6"])
    for c in ("0.00", "0.01", "0.05", "0.07", "0.10"):
        V[f"disc_eq_{c}"] = (f"SELECT count(*) AS n FROM LineItem WHERE l_discount = {c}",
                             f"SELECT count(*) AS n FROM lineitem WHERE l_discount = {c}", dict(columns=("n",)))
    V["disc_in"] = ("SELECT count(*) AS n FROM LineItem WHERE l_discount IN [0.05, 0.06, 0.07]",
                    "SELECT count(*) AS n FROM lineitem WHERE l_discount IN (0.05, 0.06, 0.07)", dict(columns=("n",)))
    # Q6 over an empty range: what an aggregate over nothing answers
    V["q6_empty"] = (l1_tpc.Q6_ARCADE.replace("'1994-01-01'", "'2001-01-01'").replace("'1995-01-01'", "'2002-01-01'"),
                     l1_tpc.Q6_SQLITE.replace("'1994-01-01'", "'2001-01-01'").replace("'1995-01-01'", "'2002-01-01'"), D["q6"])
    # top parts with other limits
    for n in (1, 3, 10, 50, 1000):
        V[f"top_parts_{n}"] = (l1_tpc.ARCADE_OLAP["top_parts"].replace("LIMIT 10", f"LIMIT {n}"),
                               l1_tpc.TOP_PARTS_SQL.replace("LIMIT 10", f"LIMIT {n}"), D["top_parts"])
    V["top_parts_asc"] = (l1_tpc.ARCADE_OLAP["top_parts"].replace("rev DESC", "rev ASC"),
                          l1_tpc.TOP_PARTS_SQL.replace("rev DESC", "rev ASC"), D["top_parts"])
    # ship mode and by month under a shipdate range (the indexed column)
    for a, b in (("1994-01-01", "1995-01-01"), ("1992-01-02", "1992-01-03"), ("1998-12-01", "1999-01-01"),
                 ("1995-06", "1995-07"), ("1996-02-29", "1996-03-01")):
        w = f"WHERE l_shipdate >= '{a}' AND l_shipdate < '{b}' "
        V[f"ship_mode_{a}_{b}"] = (l1_tpc.ARCADE_OLAP["ship_mode"].replace("GROUP BY", w + "GROUP BY"),
                                   l1_tpc.SHIP_MODE_SQL.replace("GROUP BY", w + "GROUP BY"), D["ship_mode"])
        V[f"by_month_{a}_{b}"] = (l1_tpc.ARCADE_OLAP["by_month"].replace("GROUP BY", w + "GROUP BY"),
                                  l1_tpc.BY_MONTH_TEXT.replace("GROUP BY", w + "GROUP BY"), D["by_month"])
    # the string index on its own: every comparison against boundary and partial keys
    keys = ["", "1992", "1992-01-02", "1994-01-01", "1995-06", "1995-06-17", "1995-06-17x",
            "1998-12-01", "1998-12-02", "1999", "2"]
    for k in keys:
        for op in ("<", "<=", ">", ">=", "="):
            V[f"idx_{op}_{k or 'EMPTY'}"] = (f"SELECT count(*) AS n FROM LineItem WHERE l_shipdate {op} '{k}'",
                                             f"SELECT count(*) AS n FROM lineitem WHERE l_shipdate {op} '{k}'",
                                             dict(columns=("n",)))
    rng = random.Random(20261004)
    days = [f"{y}-{m:02d}-{d:02d}" for y in range(1992, 1999) for m in range(1, 13) for d in (1, 9, 17, 28)]
    for i in range(40):
        a, b = sorted(rng.sample(days, 2))
        if i % 5 == 0:
            a, b = b, a     # an empty range on purpose
        V[f"rng_{i}_{a}_{b}"] = (f"SELECT count(*) AS n, sum(l_quantity) AS q FROM LineItem WHERE l_shipdate >= '{a}' AND l_shipdate < '{b}'",
                                 f"SELECT count(*) AS n, sum(l_quantity) AS q FROM lineitem WHERE l_shipdate >= '{a}' AND l_shipdate < '{b}'",
                                 dict(columns=("n", "q"), coerce={"q": "num"}))
        V[f"btw_{i}_{a}_{b}"] = (f"SELECT count(*) AS n FROM LineItem WHERE l_shipdate BETWEEN '{a}' AND '{b}'",
                                 f"SELECT count(*) AS n FROM lineitem WHERE l_shipdate BETWEEN '{a}' AND '{b}'",
                                 dict(columns=("n",)))
    return V


def oltp(adapter, keys, n_ops=200):
    """The lane's transactional sequence on one adapter, then every table it wrote."""
    rng = random.Random(l1_tpc.SEED)
    drawn = []
    for i in range(n_ops):
        k = int(keys[rng.randrange(len(keys))])
        drawn.append(k)
        adapter.new_order(i, k)
    for _ in range(n_ops):
        adapter.payment(rng.randrange(n_ops))
    res = {"orders": native(adapter.oltp_scan()), "payments_n": adapter.payments_n()}
    for i in range(n_ops):
        adapter.crud_insert(i, drawn[i])
    res["crud_after_insert"] = native(adapter.crud_scan())
    res["crud_read"] = [native(adapter.crud_read(i)) for i in range(0, n_ops, 7)]
    for i in range(n_ops):
        adapter.crud_update(i)
    res["crud_after_update"] = native(adapter.crud_scan())
    for i in range(0, n_ops, 2):
        adapter.crud_delete(i)
    res["crud_after_delete_half"] = native(adapter.crud_scan())
    res["drawn"] = drawn
    return res


def main():
    out = {"sf": l1_tpc.SF, "variants": {}}
    li, part = l1_tpc.load_lineitems(), l1_tpc.load_part()
    out["n_lineitem"] = len(li)
    arc = l1_tpc.ArcadeTPC()
    arc.connect()
    out["engine"] = engine_stamp()
    log("engine", out["engine"])
    t = time.time()
    arc.build(li, part)
    out["arcade_build_s"] = round(time.time() - t, 1)
    log("arcade built", out["arcade_build_s"])
    sq = l1_tpc.SQLiteTPC()
    sq.connect()
    sq.build(l1_tpc.load_lineitems(), part)
    log("sqlite built")
    out["counts"] = {"arcade": arc.db.query("sql", "SELECT count(*) AS n FROM LineItem").to_list()[0]["n"],
                     "sqlite": sq.cx.execute("SELECT count(*) FROM lineitem").fetchone()[0]}
    # the five published queries first, as the lane runs them
    V = {q: (l1_tpc.ARCADE_OLAP[q], l1_tpc.SQLITE_OLAP[q], l1_tpc.OLAP_DIGEST[q]) for q in l1_tpc.OLAP_QUERIES}
    V.update(variants())
    n_bad = 0
    for name, (a_sql, s_sql, kw) in V.items():
        l1_tpc.ARCADE_OLAP[name] = a_sql
        l1_tpc.SQLITE_OLAP[name] = s_sql
        rec = {"arcade_sql": a_sql, "sqlite_sql": s_sql}
        try:
            ra = arc.olap(name)
            rec["arcade"] = native(ra)
            rec["arcade_digest"] = bench_common.result_digest(ra, **kw)
        except Exception as e:  # noqa: BLE001
            rec["arcade_error"] = f"{type(e).__name__}: {str(e)[:400]}"
        rs = sq.olap(name)
        rec["sqlite"] = native(rs)
        rec["sqlite_digest"] = bench_common.result_digest(rs, **kw)
        rec["agree"] = rec.get("arcade_digest", {}).get("digest") == rec["sqlite_digest"]["digest"]
        if not rec["agree"]:
            n_bad += 1
            log("DISAGREE", name, rec.get("arcade_digest", rec.get("arcade_error")), rec["sqlite_digest"])
        out["variants"][name] = rec
    log(f"olap variants: {len(V)} run, {n_bad} disagree")
    keys = part["p_partkey"].tolist()
    oa = oltp(arc, keys)
    oa["stock"] = native(arc.db.query("sql", "SELECT p_partkey, stock FROM Part WHERE stock <> 100 ORDER BY p_partkey").to_list())
    oa["payments"] = native(arc.db.query("sql", "SELECT okey, pkey, amount FROM Payment").to_list())
    os_ = oltp(sq, keys)
    os_["stock"] = native(sq.cx.execute("SELECT p_partkey, stock FROM part WHERE stock <> 100 ORDER BY p_partkey").fetchall())
    os_["payments"] = native(sq.cx.execute("SELECT okey, pkey, amount FROM payments").fetchall())
    from collections import Counter
    exp_stock = sorted((k, 100 - c) for k, c in Counter(oa["drawn"]).items())
    out["oltp"] = {"arcade": oa, "sqlite": os_, "expected_stock": exp_stock}
    chk = {}
    for k in ("orders", "crud_after_insert", "crud_after_update", "crud_after_delete_half"):
        kw = l1_tpc.OLTP_STATE_DIGEST if k == "orders" else l1_tpc.CRUD_DIGEST
        chk[k] = (bench_common.result_digest(oa[k], **kw)["digest"] == bench_common.result_digest(os_[k], **kw)["digest"])
    chk["stock_arcade_expected"] = [tuple(x.values()) if isinstance(x, dict) else tuple(x) for x in oa["stock"]] == [tuple(x) for x in exp_stock]
    chk["stock_sqlite_expected"] = [tuple(x) for x in os_["stock"]] == [tuple(x) for x in exp_stock]
    pa = sorted((int(r["okey"]), int(r["pkey"]), float(r["amount"])) for r in oa["payments"])
    ps = sorted((int(r[0]), int(r[1]), float(r[2])) for r in os_["payments"])
    chk["payments_equal"] = pa == ps
    chk["crud_read_equal"] = json.dumps(oa["crud_read"], sort_keys=True) == json.dumps(
        [[dict(zip(("ckey", "pkey", "qty"), r)) for r in rr] for rr in os_["crud_read"]], sort_keys=True)
    out["oltp_check"] = chk
    log("oltp check", chk)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1, default=str)
    log("wrote", OUT)
    arc.close()
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        os._exit(1)
