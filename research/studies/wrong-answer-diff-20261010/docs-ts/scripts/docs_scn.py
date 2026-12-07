# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Documents lane (l1_tpc.py docs_olap) differential: the lane's own ArcadeDB statements over varied data, mutations, reopen, served, tx, index/no index."""
import sys, os, random, json
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *

LI_NAMES = ["l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode", "l_tax"]
LI_KINDS = "LLDDDSSSSD"
LI_DUCK = ["BIGINT", "BIGINT", "DOUBLE", "DOUBLE", "DOUBLE", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "DOUBLE"]
MODES = ["AIR", "MAIL", "RAIL", "SHIP", "TRUCK", "REG AIR", "FOB"]


def fnum(v):
    if v is None:
        return "\\N"
    if isinstance(v, float):
        if v != v:
            return "NaN"
        if v in (float("inf"), float("-inf")):
            return "Infinity" if v > 0 else "-Infinity"
        return repr(v)
    return str(v)


def gen(n, seed, flavor, path):
    r = np.random.default_rng(seed)
    rows = []
    base = np.datetime64("1992-01-02")
    for i in range(n):
        okey = int(r.integers(1, max(2, n // 4 + 2)))
        if flavor == "skew":
            pk = 7 if r.random() < 0.5 else int(r.integers(1, 2000))
        else:
            pk = int(r.integers(1, max(2, n // 5 + 2)))
        qty = float(r.integers(1, 51))
        price = round(float(r.integers(90000, 10500000)) / 100.0, 2)
        disc = round(int(r.integers(0, 11)) / 100.0, 2)
        tax = round(int(r.integers(0, 9)) / 100.0, 2)
        rf = "RAN"[int(r.integers(0, 3))]
        ls = "OF"[int(r.integers(0, 2))]
        sd = str(base + int(r.integers(0, 2526)))
        sm = MODES[int(r.integers(0, 7))]
        rows.append([okey, pk, qty, price, disc, rf, ls, sd, sm, tax])
    if flavor == "nulls" and n:
        for row in rows:
            for j in range(10):
                if r.random() < 0.08:
                    row[j] = None
    if flavor == "edge" and n >= 20:
        # boundary values and odd strings, scattered
        rows[0][0] = -(1 << 63)
        rows[1][0] = (1 << 63) - 1
        rows[2][1] = -(1 << 63)
        rows[3][1] = (1 << 63) - 1
        rows[4][1] = 0
        rows[5][2] = 1e308
        rows[6][2] = 1e308
        rows[7][2] = -0.0
        rows[8][2] = 0.0
        rows[9][4] = float("nan")
        rows[10][9] = -0.0
        rows[11][3] = 4.9e-324
        rows[12][8] = "x" * 6000
        rows[13][5] = "é日本語"
        rows[14][8] = ""
        rows[15][7] = "0000-01-01"
        rows[16][7] = "9999-12-31"
        rows[17][7] = "not-a-date"
        rows[18][7] = ""
        rows[19][7] = "1998-09-02"       # exactly the Q1 cutoff
        for j in range(20, min(n, 60)):
            rows[j][7] = "1994-01-01" if j % 2 else "1995-01-01"   # exactly the Q6 bounds
            rows[j][4] = 0.05 if j % 3 == 0 else (0.07 if j % 3 == 1 else 0.06)
    with open(path, "w") as f:
        for row in rows:
            f.write("\t".join(fnum(v) if not isinstance(v, str) else v for v in row) + "\n")
    return path


def q(id, arc, duck, rec=True, ordered=False, tx=False, params=None, **kw):
    op = {"op": "sql", "id": id, "text": arc, "rec": rec, "tx": tx, "twin": duck}
    if params:
        op["params"] = params
    op.update(kw)
    return op


Q1_ARC = ("SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty, sum(l_extendedprice) AS sum_base, "
          "sum(l_extendedprice * (1 - l_discount)) AS sum_disc, sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) AS sum_charge, "
          "avg(l_quantity) AS avg_qty, avg(l_extendedprice) AS avg_price, avg(l_discount) AS avg_disc, count(*) AS n "
          "FROM LineItem WHERE l_shipdate <= '{d}' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus")
Q6_ARC = ("SELECT sum(l_extendedprice * l_discount) AS revenue, count(*) AS n FROM LineItem WHERE l_shipdate >= '{a}' AND l_shipdate < '{b}' "
          "AND l_discount BETWEEN {lo} AND {hi} AND l_quantity < {q}")


def duckify(t):
    # ArcadeDB's + and - treat a NULL operand as the identity (MathExpression, deliberate, #8303), * and / give NULL: the twin spells that out
    return (t.replace("LineItem", "lineitem").replace("(1 - l_discount)", "(1 - coalesce(l_discount, 0))").replace("(1 + l_tax)", "(1 + coalesce(l_tax, 0))"))


def queries(prefix, tx=False, full=True):
    ops = []
    P = lambda s: f"{prefix}.{s}"
    for d in ["1998-09-02", "1992-01-01", "1998-12-31", "1995-06-17", "1994-01-01"]:
        t = Q1_ARC.format(d=d)
        ops.append(q(P(f"q1[{d}]"), t, duckify(t), ordered=True, tx=tx))
    for (a, b, lo, hi, qq) in [("1994-01-01", "1995-01-01", 0.05, 0.07, 24), ("1994-01-01", "1994-01-01", 0.05, 0.07, 24), ("1990-01-01", "2000-01-01", 0.0, 0.1, 51),
                               ("1994-01-01", "1995-01-01", 0.06, 0.06, 24), ("1994-01-01", "1995-01-01", 0.055, 0.065, 24), ("1994-01-01", "1995-01-01", 0.07, 0.05, 24),
                               ("1994-01-01", "1994-01-02", 0.05, 0.07, 1), ("1993-01-01", "1996-01-01", 0.05, 0.07, 0), ("1994-01-01", "1995-01-01", 0.05, 0.07, 24.5)]:
        t = Q6_ARC.format(a=a, b=b, lo=lo, hi=hi, q=qq)
        ops.append(q(P(f"q6[{a},{b},{lo},{hi},{qq}]"), t, duckify(t), tx=tx))
    ops.append(q(P("top_parts"), "SELECT l_partkey, sum(l_extendedprice * (1 - l_discount)) AS rev FROM LineItem GROUP BY l_partkey ORDER BY rev DESC, l_partkey ASC LIMIT 10",
                 duckify("SELECT l_partkey, sum(l_extendedprice * (1 - l_discount)) AS rev FROM lineitem GROUP BY l_partkey ORDER BY rev DESC NULLS LAST, l_partkey ASC NULLS FIRST LIMIT 10"), ordered=True, tx=tx))
    ops.append(q(P("ship_mode"), "SELECT l_shipmode, count(*) AS n FROM LineItem GROUP BY l_shipmode ORDER BY l_shipmode",
                 "SELECT l_shipmode, count(*) AS n FROM lineitem GROUP BY l_shipmode ORDER BY l_shipmode NULLS FIRST", ordered=True, tx=tx))
    ops.append(q(P("by_month"), "SELECT l_shipdate.substring(0, 7) AS m, sum(l_extendedprice * (1 - l_discount)) AS rev, count(*) AS n FROM LineItem GROUP BY m ORDER BY m",
                 duckify("SELECT substr(l_shipdate, 1, 7) AS m, sum(l_extendedprice * (1 - l_discount)) AS rev, count(*) AS n FROM lineitem GROUP BY m ORDER BY m NULLS FIRST"), ordered=True, tx=tx))
    if not full:
        return ops
    more = [
        ("count", "SELECT count(*) AS n FROM LineItem", None, False),
        ("count_col", "SELECT count(l_discount) AS n, count(l_shipdate) AS m FROM LineItem", None, False),
        ("minmax", "SELECT min(l_extendedprice) AS lo, max(l_extendedprice) AS hi, min(l_shipdate) AS d0, max(l_shipdate) AS d1 FROM LineItem", None, False),
        ("sumavg", "SELECT sum(l_quantity) AS s, avg(l_quantity) AS a, sum(l_discount) AS sd, avg(l_tax) AS at FROM LineItem", None, False),
        ("grp_flag", "SELECT l_returnflag, count(*) AS n, min(l_shipdate) AS mn, max(l_shipdate) AS mx, sum(l_tax) AS st FROM LineItem GROUP BY l_returnflag", None, False),
        ("distinct_mode", "SELECT DISTINCT l_shipmode FROM LineItem", None, False),
        ("count_distinct", "SELECT count(DISTINCT l_partkey) AS n FROM LineItem", None, False),
        ("grp2_high", "SELECT l_orderkey, l_partkey, sum(l_quantity) AS q, count(*) AS n FROM LineItem GROUP BY l_orderkey, l_partkey ORDER BY l_orderkey, l_partkey LIMIT 100", None, True),
        ("grp_part_all", "SELECT l_partkey, count(*) AS n, sum(l_extendedprice) AS s FROM LineItem GROUP BY l_partkey ORDER BY l_partkey", None, True),
        ("grp_part_sub", "SELECT count(*) AS groups, sum(n) AS total FROM (SELECT l_partkey, count(*) AS n FROM LineItem GROUP BY l_partkey)", "SELECT count(*) AS groups, sum(n) AS total FROM (SELECT l_partkey, count(*) AS n FROM lineitem GROUP BY l_partkey)", False),
        ("in_str", "SELECT count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE l_shipmode IN ['AIR','MAIL','NOPE']", "SELECT count(*) AS n, sum(l_quantity) AS s FROM lineitem WHERE l_shipmode IN ('AIR','MAIL','NOPE')", False),
        ("in_num", "SELECT count(*) AS n FROM LineItem WHERE l_partkey IN [1,2,3,7,11,999999]", "SELECT count(*) AS n FROM lineitem WHERE l_partkey IN (1,2,3,7,11,999999)", False),
        ("between_qty", "SELECT count(*) AS n, sum(l_extendedprice) AS s FROM LineItem WHERE l_quantity BETWEEN 10 AND 20", None, False),
        ("between_date", "SELECT count(*) AS n FROM LineItem WHERE l_shipdate BETWEEN '1994-01-01' AND '1994-12-31'", None, False),
        ("top_price", "SELECT l_extendedprice FROM LineItem ORDER BY l_extendedprice DESC LIMIT 20", "SELECT l_extendedprice FROM lineitem ORDER BY l_extendedprice DESC NULLS LAST LIMIT 20", True),
        ("low_price", "SELECT l_extendedprice FROM LineItem ORDER BY l_extendedprice ASC LIMIT 20", "SELECT l_extendedprice FROM lineitem ORDER BY l_extendedprice ASC NULLS FIRST LIMIT 20", True),
        ("eq_date", "SELECT count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE l_shipdate = '1994-01-01'", None, False),
        ("eq_mode_flag", "SELECT count(*) AS n FROM LineItem WHERE l_shipmode = 'AIR' AND l_returnflag = 'R' AND l_discount >= 0.05", None, False),
        ("ge_disc_plain", "SELECT count(*) AS n FROM LineItem WHERE l_discount >= 0.05", None, False),
        ("le_disc_plain", "SELECT count(*) AS n FROM LineItem WHERE l_discount <= 0.07", None, False),
        ("gt_disc_plain", "SELECT count(*) AS n FROM LineItem WHERE l_discount > 0.05", None, False),
        ("lt_disc_plain", "SELECT count(*) AS n FROM LineItem WHERE l_discount < 0.07", None, False),
        ("eq_disc_plain", "SELECT count(*) AS n FROM LineItem WHERE l_discount = 0.05", None, False),
        ("is_null", "SELECT count(*) AS n FROM LineItem WHERE l_discount IS NULL", None, False),
        ("is_notnull", "SELECT count(*) AS n FROM LineItem WHERE l_shipdate IS NOT NULL", None, False),
        ("arith_null", "SELECT sum(l_extendedprice * (1 - l_discount)) AS s, count(*) AS n FROM LineItem WHERE l_discount IS NULL", None, False),
        ("group_null_key", "SELECT l_returnflag, l_linestatus, count(*) AS n FROM LineItem GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus", None, True),
    ]
    for name, arc, duck, ordered in more:
        d = duck or duckify(arc)
        pass
        ops.append(q(P(name), arc, d, ordered=ordered, tx=tx))
    extra = [
        ("int_aggs", "SELECT sum(l_orderkey) AS s, avg(l_orderkey) AS a, min(l_orderkey) AS lo, max(l_orderkey) AS hi, count(l_orderkey) AS c FROM LineItem", None, False),
        ("int_sum_add", "SELECT sum(l_orderkey + l_partkey) AS s FROM LineItem", "SELECT sum(coalesce(l_orderkey, 0) + coalesce(l_partkey, 0)) AS s FROM lineitem", False),
        ("int_sum_mul", "SELECT sum(l_orderkey * 3) AS s FROM LineItem", None, False),
        ("int_mod", "SELECT l_orderkey % 7 AS m, count(*) AS n FROM LineItem GROUP BY m ORDER BY m", None, True),
        ("int_div", "SELECT count(*) AS n FROM LineItem WHERE l_orderkey / 2 > 100", "SELECT count(*) AS n FROM lineitem WHERE l_orderkey / 2 > 100", False),
        ("like_prefix", "SELECT l_shipmode, count(*) AS n FROM LineItem WHERE l_shipmode LIKE 'R%' GROUP BY l_shipmode ORDER BY l_shipmode", None, True),
        ("not_in", "SELECT count(*) AS n FROM LineItem WHERE l_shipmode NOT IN ['AIR','MAIL']", "SELECT count(*) AS n FROM lineitem WHERE l_shipmode NOT IN ('AIR','MAIL')", False),
        ("group_expr", "SELECT l_shipdate.substring(0, 4) AS y, count(*) AS n, sum(l_extendedprice) AS s FROM LineItem GROUP BY l_shipdate.substring(0, 4) ORDER BY y",
         "SELECT substr(l_shipdate, 1, 4) AS y, count(*) AS n, sum(l_extendedprice) AS s FROM lineitem GROUP BY substr(l_shipdate, 1, 4) ORDER BY y", True),
        ("distinct2", "SELECT DISTINCT l_returnflag, l_linestatus FROM LineItem ORDER BY l_returnflag, l_linestatus", None, True),
        ("distinct_sub", "SELECT count(*) AS n FROM (SELECT DISTINCT l_orderkey, l_partkey FROM LineItem)", "SELECT count(*) AS n FROM (SELECT DISTINCT l_orderkey, l_partkey FROM lineitem)", False),
        ("having", "SELECT l_returnflag, count(*) AS n FROM LineItem GROUP BY l_returnflag HAVING count(*) > 100 ORDER BY l_returnflag", None, True),
        ("notbetween", "SELECT count(*) AS n FROM LineItem WHERE l_quantity IN [1.0, 2.0, 3.0] AND l_discount NOT BETWEEN 0.02 AND 0.06", "SELECT count(*) AS n FROM lineitem WHERE l_quantity IN (1.0, 2.0, 3.0) AND l_discount NOT BETWEEN 0.02 AND 0.06", False),
        ("mulquot", "SELECT max(l_extendedprice * l_quantity) AS m, min(l_extendedprice / (l_quantity + 1)) AS q FROM LineItem", None, False),
        ("boolmix", "SELECT count(*) AS n FROM LineItem WHERE (l_discount > 0.05 OR l_tax > 0.05) AND NOT (l_quantity < 10)", None, False),
        ("coalesce", "SELECT sum(coalesce(l_discount, 0)) AS s, count(*) AS n FROM LineItem", "SELECT sum(coalesce(l_discount, 0)) AS s, count(*) AS n FROM lineitem", False),
        ("ifnull_grp", "SELECT ifnull(l_shipmode, 'NONE') AS m, count(*) AS n FROM LineItem GROUP BY ifnull(l_shipmode, 'NONE') ORDER BY m", "SELECT coalesce(l_shipmode, 'NONE') AS m, count(*) AS n FROM lineitem GROUP BY coalesce(l_shipmode, 'NONE') ORDER BY m", True),
        ("order_two_keys", "SELECT l_orderkey, l_partkey, l_shipdate FROM LineItem ORDER BY l_shipdate DESC, l_orderkey, l_partkey, l_quantity, l_extendedprice LIMIT 30", None, True),
        ("skip_limit", "SELECT l_orderkey, l_partkey, l_quantity, l_extendedprice, l_shipdate FROM LineItem ORDER BY l_orderkey, l_partkey, l_quantity, l_extendedprice, l_shipdate SKIP 40 LIMIT 15",
         "SELECT l_orderkey, l_partkey, l_quantity, l_extendedprice, l_shipdate FROM lineitem ORDER BY l_orderkey, l_partkey, l_quantity, l_extendedprice, l_shipdate LIMIT 15 OFFSET 40", True),
    ]
    extra += [
        ("grp_cd", "SELECT l_returnflag, count(DISTINCT l_partkey) AS n FROM LineItem GROUP BY l_returnflag ORDER BY l_returnflag", None, True),
        ("grp_cd2", "SELECT l_shipmode, count(DISTINCT l_returnflag) AS a, count(DISTINCT l_orderkey) AS b, count(*) AS c FROM LineItem GROUP BY l_shipmode ORDER BY l_shipmode", None, True),
        ("grp_sd", "SELECT l_returnflag, sum(DISTINCT l_discount) AS s, avg(DISTINCT l_quantity) AS a FROM LineItem GROUP BY l_returnflag ORDER BY l_returnflag", None, True),
        ("rng_cd", "SELECT count(*) AS n, count(DISTINCT l_partkey) AS d FROM LineItem WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01'", None, False),
        ("grp_multi_agg", "SELECT l_returnflag, l_linestatus, l_shipmode, count(*) AS n, min(l_shipdate) AS lo, max(l_shipdate) AS hi, sum(l_quantity) AS q, avg(l_tax) AS t FROM LineItem GROUP BY l_returnflag, l_linestatus, l_shipmode ORDER BY l_returnflag, l_linestatus, l_shipmode", None, True),
        ("grp_where_idx", "SELECT l_shipmode, count(*) AS n, sum(l_extendedprice) AS s FROM LineItem WHERE l_shipdate >= '1995-01-01' AND l_shipdate <= '1995-12-31' GROUP BY l_shipmode ORDER BY l_shipmode", None, True),
        ("ixord_desc", "SELECT l_shipdate FROM LineItem ORDER BY l_shipdate DESC LIMIT 25", "SELECT l_shipdate FROM lineitem ORDER BY l_shipdate DESC LIMIT 25", True),
        ("ixord_asc", "SELECT l_shipdate FROM LineItem ORDER BY l_shipdate LIMIT 25", "SELECT l_shipdate FROM lineitem ORDER BY l_shipdate LIMIT 25", True),
        ("ixord_ge", "SELECT l_shipdate FROM LineItem WHERE l_shipdate >= '1996-03-04' ORDER BY l_shipdate LIMIT 40", "SELECT l_shipdate FROM lineitem WHERE l_shipdate >= '1996-03-04' ORDER BY l_shipdate LIMIT 40", True),
        ("ixord_lt_desc", "SELECT l_shipdate FROM LineItem WHERE l_shipdate < '1996-03-04' ORDER BY l_shipdate DESC SKIP 7 LIMIT 40", "SELECT l_shipdate FROM lineitem WHERE l_shipdate < '1996-03-04' ORDER BY l_shipdate DESC LIMIT 40 OFFSET 7", True),
        ("ixord_between", "SELECT l_shipdate FROM LineItem WHERE l_shipdate BETWEEN '1993-01-01' AND '1993-02-01' ORDER BY l_shipdate DESC LIMIT 50", "SELECT l_shipdate FROM lineitem WHERE l_shipdate BETWEEN '1993-01-01' AND '1993-02-01' ORDER BY l_shipdate DESC LIMIT 50", True),
        ("ixord_all_count", "SELECT count(*) AS n FROM (SELECT l_shipdate FROM LineItem ORDER BY l_shipdate)", "SELECT count(*) AS n FROM lineitem", False),
        ("ix_minmax", "SELECT min(l_shipdate) AS lo, max(l_shipdate) AS hi FROM LineItem", None, False),
        ("ix_distinct", "SELECT DISTINCT l_shipdate FROM LineItem ORDER BY l_shipdate DESC LIMIT 20", "SELECT DISTINCT l_shipdate FROM lineitem ORDER BY l_shipdate DESC LIMIT 20", True),
        ("ix_null_date", "SELECT count(*) AS n FROM LineItem WHERE l_shipdate IS NULL", None, False),
        ("ix_eq_in", "SELECT count(*) AS n FROM LineItem WHERE l_shipdate IN ['1994-01-01', '1995-01-01', '1996-02-29', '1993-03-01']", "SELECT count(*) AS n FROM lineitem WHERE l_shipdate IN ('1994-01-01', '1995-01-01', '1996-02-29', '1993-03-01')", False),
    ]
    for name, arc, duck, ordered in extra:
        ops.append(q(P("x." + name), arc, duck or duckify(arc), ordered=ordered, tx=tx))
    # the range fractions the index-range parallel scan decides on (6%, 24%, 60% of the type by worker count): the same aggregates over date ranges of
    # growing width, plus a row-returning form with a total order
    import datetime
    d0 = datetime.date(1992, 1, 2)
    for f0, f1 in [(0.30, 0.305), (0.30, 0.32), (0.10, 0.15), (0.20, 0.28), (0.40, 0.52), (0.05, 0.25), (0.10, 0.45), (0.0, 0.5), (0.2, 0.9), (0.0, 1.0), (0.97, 1.0)]:
        a = (d0 + datetime.timedelta(days=int(2526 * f0))).isoformat()
        b = (d0 + datetime.timedelta(days=int(2526 * f1))).isoformat()
        arc = f"SELECT count(*) AS n, sum(l_extendedprice) AS s, min(l_orderkey) AS mo, max(l_partkey) AS mp, avg(l_discount) AS ad FROM LineItem WHERE l_shipdate >= '{a}' AND l_shipdate < '{b}'"
        ops.append(q(P(f"frac[{f0},{f1}]"), arc, duckify(arc), tx=tx))
        arc = f"SELECT l_returnflag, l_linestatus, count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE l_shipdate >= '{a}' AND l_shipdate < '{b}' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus"
        ops.append(q(P(f"fracg[{f0},{f1}]"), arc, duckify(arc), ordered=True, tx=tx))
        arc = f"SELECT l_orderkey, l_partkey, l_shipdate FROM LineItem WHERE l_shipdate BETWEEN '{a}' AND '{b}' ORDER BY l_orderkey, l_partkey, l_shipdate LIMIT 25"
        ops.append(q(P(f"fracr[{f0},{f1}]"), arc, duckify(arc), ordered=True, tx=tx))
        arc = f"SELECT count(*) AS n FROM LineItem WHERE l_shipdate > '{a}' AND l_shipdate <= '{b}' AND l_discount BETWEEN 0.02 AND 0.06"
        ops.append(q(P(f"fracf[{f0},{f1}]"), arc, duckify(arc), tx=tx))
    return ops


def point_lookups(prefix, keys, col="l_orderkey"):
    ops = []
    for k in keys:
        ops.append(q(f"{prefix}.pt[{col}={k}]", f"SELECT count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE {col} = :k",
                     f"SELECT count(*) AS n, sum(l_quantity) AS s FROM lineitem WHERE {col} = {k}", params={"k": k}))
    return ops


def scenario(n, seed, flavor, tag, pars=3, buckets=None, with_served=True, big_ops=True, mode="async"):
    f = f"{W}/data-{tag}.tsv"
    if flavor == "real":      # DuckDB's own dbgen TPC-H line items (SF0.1, 600,572 rows), the data the lane loads at SF1
        f = f"{W}/data-tpch-sf0.1.tsv"
        n = 600572
    else:
        gen(n, seed, flavor, f)
    buckets = buckets or pars
    ops = [{"op": "fresh"}]
    ops.append({"op": "sql", "id": "ddl.type", "text": f"CREATE DOCUMENT TYPE LineItem BUCKETS {buckets}", "cmd": True})
    for nm, k in zip(LI_NAMES, LI_KINDS):
        ops.append({"op": "sql", "id": "ddl." + nm, "text": f"CREATE PROPERTY LineItem.{nm} " + {"S": "STRING", "L": "LONG", "D": "DOUBLE"}[k], "cmd": True})
    ops.append({"op": "load", "type": "LineItem", "file": f, "cols": LI_KINDS, "names": LI_NAMES, "mode": mode, "par": pars,
                "twin_table": "lineitem", "twin_types": LI_DUCK})
    keys = list(range(1, 6)) + [n // 8 + 1, 999999]
    ops += queries("A.noidx", full=True)
    ops += queries("A.noidx.tx", tx=True, full=False)
    ops += point_lookups("A.noidx", keys)
    ops.append({"op": "sql", "id": "ddl.idx_ship", "text": "CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE", "cmd": True})
    ops += queries("B.idxship", full=True)
    ops += queries("B.idxship.tx", tx=True, full=False)
    ops.append({"op": "sql", "id": "ddl.idx_okey", "text": "CREATE INDEX ON LineItem (l_orderkey) NOTUNIQUE", "cmd": True})
    ops += point_lookups("B.idxokey", keys)
    # mutations: update non-indexed, update indexed, delete via index range, delete by scan, insert
    ops.append(q("M1.upd_disc", "UPDATE LineItem SET l_discount = 0.1 WHERE l_orderkey % 7 = 3", "UPDATE lineitem SET l_discount = 0.1 WHERE l_orderkey % 7 = 3", rec=False, cmd=True))
    ops.append(q("M2.upd_ship", "UPDATE LineItem SET l_shipdate = '1998-12-01' WHERE l_partkey = 5", "UPDATE lineitem SET l_shipdate = '1998-12-01' WHERE l_partkey = 5", rec=False, cmd=True))
    ops.append(q("M3.del_range", "DELETE FROM LineItem WHERE l_shipdate < '1993-03-01'", "DELETE FROM lineitem WHERE l_shipdate < '1993-03-01'", rec=False, cmd=True))
    ops.append(q("M4.del_scan", "DELETE FROM LineItem WHERE l_quantity = 17 AND l_returnflag = 'A'", "DELETE FROM lineitem WHERE l_quantity = 17 AND l_returnflag = 'A'", rec=False, cmd=True))
    ops.append(q("M5.ins", "INSERT INTO LineItem SET l_orderkey = 424242, l_partkey = 5, l_quantity = 3.0, l_extendedprice = 123.45, l_discount = 0.05, l_returnflag = 'A', l_linestatus = 'F', l_shipdate = '1994-06-01', l_shipmode = 'AIR', l_tax = 0.02",
                 "INSERT INTO lineitem VALUES (424242, 5, 3.0, 123.45, 0.05, 'A', 'F', '1994-06-01', 'AIR', 0.02)", rec=False, cmd=True))
    ops += queries("C.afterdml", full=True)
    ops += point_lookups("C.afterdml", keys + [424242])
    # tx with uncommitted change visible, then rollback
    ops.append({"op": "begin", "twin": "BEGIN"})
    ops.append(q("T1.upd_in_tx", "UPDATE LineItem SET l_quantity = 1.0 WHERE l_shipmode = 'AIR'", "UPDATE lineitem SET l_quantity = 1.0 WHERE l_shipmode = 'AIR'", rec=False, cmd=True))
    ops += queries("T.intx", full=False)
    ops.append({"op": "rollback", "twin": "ROLLBACK"})
    ops += queries("T.afterrollback", full=False)
    if os.environ.get("DOCS_HEAVY"):
        # heavy churn on the indexed column: move a fifth of the keys onto one hot key, delete a band of dates, re-insert a few thousand rows, rebuild the index, reopen
        ops.append(q("H1.upd_hot", "UPDATE LineItem SET l_shipdate = '1999-01-01' WHERE l_orderkey % 5 = 0", "UPDATE lineitem SET l_shipdate = '1999-01-01' WHERE l_orderkey % 5 = 0", rec=False, cmd=True))
        ops += queries("H.after_hot", full=True)
        ops.append(q("H2.del_band", "DELETE FROM LineItem WHERE l_shipdate >= '1996-01-01' AND l_shipdate < '1997-06-01'", "DELETE FROM lineitem WHERE l_shipdate >= '1996-01-01' AND l_shipdate < '1997-06-01'", rec=False, cmd=True))
        ops += queries("H.after_del", full=True)
        for i in range(3000):
            d = f"199{5 + i % 3}-{1 + i % 12:02d}-{1 + i % 28:02d}"
            ops.append(q(f"H3.ins{i}", f"INSERT INTO LineItem SET l_orderkey = {900000 + i}, l_partkey = {i % 97}, l_quantity = {1 + i % 50}.0, l_extendedprice = {1000 + i}.25, l_discount = 0.0{i % 10}, l_returnflag = 'R', l_linestatus = 'F', l_shipdate = '{d}', l_shipmode = 'AIR', l_tax = 0.0{i % 9}",
                         f"INSERT INTO lineitem VALUES ({900000 + i}, {i % 97}, {1 + i % 50}.0, {1000 + i}.25, 0.0{i % 10}, 'R', 'F', '{d}', 'AIR', 0.0{i % 9})", rec=False, cmd=True))
        ops += queries("H.after_ins", full=True)
        ops.append({"op": "sql", "id": "H4.rebuild", "text": "REBUILD INDEX *", "cmd": True})
        ops += queries("H.after_rebuild", full=True)
    ops.append({"op": "reopen"})
    ops += queries("D.reopen", full=True)
    ops += point_lookups("D.reopen", keys + [424242])
    if with_served:
        ops.append({"op": "serve"})
        ops += queries("E.served", full=True)
        ops += point_lookups("E.served", keys + [424242])
        ops.append(q("E.served.upd", "UPDATE LineItem SET l_tax = 0.03 WHERE l_partkey % 11 = 2", "UPDATE lineitem SET l_tax = 0.03 WHERE l_partkey % 11 = 2", rec=False, cmd=True))
        ops += queries("E.served2", full=False)
        ops.append({"op": "unserve"})
        ops += queries("F.unserved", full=False)
    return ops


def run_scn(tag, ops, builds=("main", "off"), jdks=("25",), apc=None, label=None):
    import duckdb
    allf = {}
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, f"{tag}", apc=apc)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None} java {eng[0]['java'] if eng else None}")
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")   # ArcadeDB sorts NULL as the smallest value
            fnd = check(ops, recs, duck, f"{tag}-{b}-{j}")
            allf[(b, j)] = fnd
    return allf


if __name__ == "__main__":
    n = int(sys.argv[1]); flavor = sys.argv[2]; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    builds = sys.argv[4].split(",") if len(sys.argv) > 4 else ["main", "off"]
    jdks = sys.argv[5].split(",") if len(sys.argv) > 5 else ["25"]
    buckets = int(sys.argv[6]) if len(sys.argv) > 6 else 3
    apc = int(sys.argv[7]) if len(sys.argv) > 7 else None
    tag = f"docs-{flavor}-{n}-s{seed}-b{buckets}" + (f"-apc{apc}" if apc else "")
    ops = scenario(n, seed, flavor, tag, pars=3, buckets=buckets)
    run_scn(tag, ops, builds=builds, jdks=jdks, apc=apc)
