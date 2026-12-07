# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Special doubles and strings in group keys, DISTINCT, equality, IN, ORDER BY, comparisons, behind a sorted index, a hash index and no index, against DuckDB:
-0.0 vs 0.0, NaN, infinities, subnormals, 0.1+0.2, huge and long and non-ASCII strings (an indexed 60 KB string)."""
import sys, os, random, math
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from docs_scn import fnum
from docs_oltp import sq

SPECIAL = [0.0, -0.0, float("nan"), float("inf"), float("-inf"), 5e-324, -5e-324, 2.2250738585072014e-308, 0.1 + 0.2, 0.3, 1e308, -1e308, 1.0, -1.0, 100.0, 0.05, 0.07, 1e-10, 123456789.125]
STRS = ["", " ", "a", "A", "b", "ab", "Ab", "é", "é", "日本語", "ß", "SS", "x" * 100, "x" * 1000, "x" * 20000, "x" * 60000, "0", "00", "1", "10", "2", "NULL", "null", "'", '"', "%", "_", "\\"]


def scenario(n, seed, tag):
    rnd = random.Random(seed)
    f = f"{W}/dbl-{tag}.tsv"
    with open(f, "w") as fh:
        for i in range(n):
            x = rnd.choice(SPECIAL) if rnd.random() < 0.85 else float(rnd.randrange(-50, 50)) / 4
            y = rnd.choice(SPECIAL)
            s = rnd.choice(STRS) if rnd.random() < 0.9 else f"s{rnd.randrange(200)}"
            fh.write(f"{i}\t{fnum(x)}\t{fnum(y)}\t{s}\n")
    ops = [{"op": "fresh"}]
    for t, idx in (("N0", None), ("N1", "NOTUNIQUE"), ("N2", "NOTUNIQUE_HASH")):
        ops.append({"op": "sql", "id": f"ddl.{t}", "cmd": True, "text": f"CREATE DOCUMENT TYPE {t} BUCKETS 3"})
        for c, ty in (("id", "LONG"), ("x", "DOUBLE"), ("y", "DOUBLE"), ("s", "STRING")):
            ops.append({"op": "sql", "id": f"ddl.{t}.{c}", "cmd": True, "text": f"CREATE PROPERTY {t}.{c} {ty}"})
        if idx:
            ops.append({"op": "sql", "id": f"ddl.{t}.idx", "cmd": True, "text": f"CREATE INDEX ON {t} (x) {idx}"})
            if "HASH" not in idx:   # a hash index page holds 16 KB: a longer key is refused with a clear message (HashProbe), so the string column is indexed sorted only
                ops.append({"op": "sql", "id": f"ddl.{t}.idxs", "cmd": True, "text": f"CREATE INDEX ON {t} (s) {idx}"})
        ops.append({"op": "twin", "text": f"CREATE TABLE {t.lower()} (id BIGINT, x DOUBLE, y DOUBLE, s VARCHAR)"})
        ops.append({"op": "load", "type": t, "file": f, "cols": "LDDS", "names": ["id", "x", "y", "s"], "mode": "async", "par": 3})
        ops.append({"op": "load_twin", "twin_table": t.lower(), "file": f, "names": ["id", "x", "y", "s"], "twin_types": ["BIGINT", "DOUBLE", "DOUBLE", "VARCHAR"]})

    def qs(ph):
        r = []
        for t in ("N0", "N1", "N2"):
            tl = t.lower()
            P = lambda s: f"{ph}.{t}.{s}"
            r += [
                sq(P("group_x"), f"SELECT x, count(*) AS n FROM {t} GROUP BY x ORDER BY x", f"SELECT x, count(*) AS n FROM {tl} GROUP BY x ORDER BY x", rec=True, ordered=True),
                sq(P("distinct_x"), f"SELECT DISTINCT x FROM {t} ORDER BY x", f"SELECT DISTINCT x FROM {tl} ORDER BY x", rec=True, ordered=True),
                sq(P("count_distinct_x"), f"SELECT count(DISTINCT x) AS n FROM {t}", f"SELECT count(DISTINCT x) AS n FROM {tl}", rec=True),
                sq(P("group_s"), f"SELECT s, count(*) AS n FROM {t} GROUP BY s ORDER BY s", f"SELECT s, count(*) AS n FROM {tl} GROUP BY s ORDER BY s", rec=True, ordered=True),
                sq(P("distinct_s"), f"SELECT count(DISTINCT s) AS n FROM {t}", f"SELECT count(DISTINCT s) AS n FROM {tl}", rec=True),
                sq(P("group_xy"), f"SELECT x, y, count(*) AS n FROM {t} GROUP BY x, y ORDER BY x, y", f"SELECT x, y, count(*) AS n FROM {tl} GROUP BY x, y ORDER BY x, y", rec=True, ordered=True),
                sq(P("minmax"), f"SELECT min(x) AS lo, max(x) AS hi, min(s) AS slo, max(s) AS shi FROM {t}", f"SELECT min(x) AS lo, max(x) AS hi, min(s) AS slo, max(s) AS shi FROM {tl}", rec=True),
                sq(P("order_x_id"), f"SELECT x, id FROM {t} ORDER BY x, id LIMIT 60", f"SELECT x, id FROM {tl} ORDER BY x, id LIMIT 60", rec=True, ordered=True),
                sq(P("order_x_desc_id"), f"SELECT x, id FROM {t} ORDER BY x DESC, id LIMIT 60", f"SELECT x, id FROM {tl} ORDER BY x DESC, id LIMIT 60", rec=True, ordered=True),
                sq(P("order_s_id"), f"SELECT s, id FROM {t} ORDER BY s, id LIMIT 60", f"SELECT s, id FROM {tl} ORDER BY s, id LIMIT 60", rec=True, ordered=True),
            ]
            for v in (0.0, -0.0, 0.3, 0.05, 1.0, 100.0, 5e-324, 1e308, 123456789.125, 0.30000000000000004):
                lit = repr(v)
                r += [
                    sq(P(f"eq[{lit}]"), f"SELECT count(*) AS n FROM {t} WHERE x = {lit}", f"SELECT count(*) AS n FROM {tl} WHERE x = {lit}", rec=True),
                    sq(P(f"eqp[{lit}]"), f"SELECT count(*) AS n FROM {t} WHERE x = :v", f"SELECT count(*) AS n FROM {tl} WHERE x = {lit}", rec=True, params={"v": v}),
                    sq(P(f"ge[{lit}]"), f"SELECT count(*) AS n FROM {t} WHERE x >= {lit}", f"SELECT count(*) AS n FROM {tl} WHERE x >= {lit}", rec=True),
                    sq(P(f"lt[{lit}]"), f"SELECT count(*) AS n FROM {t} WHERE x < {lit}", f"SELECT count(*) AS n FROM {tl} WHERE x < {lit}", rec=True),
                    sq(P(f"in[{lit}]"), f"SELECT count(*) AS n FROM {t} WHERE x IN [{lit}, 7.5]", f"SELECT count(*) AS n FROM {tl} WHERE x IN ({lit}, 7.5)", rec=True),
                ]
            r += [sq(P("between"), f"SELECT count(*) AS n FROM {t} WHERE x BETWEEN -1.0 AND 1.0", f"SELECT count(*) AS n FROM {tl} WHERE x BETWEEN -1.0 AND 1.0", rec=True)]
            for sv in ("", "a", "A", "x" * 1000, "x" * 60000, "é", "é", "10", "0"):
                short = sv if len(sv) < 12 else f"x*{len(sv)}"
                r += [sq(P(f"s_eq[{short}]"), f"SELECT count(*) AS n FROM {t} WHERE s = :v", f"SELECT count(*) AS n FROM {tl} WHERE s = '{sv}'", rec=True, params={"v": sv}),
                      sq(P(f"s_ge[{short}]"), f"SELECT count(*) AS n FROM {t} WHERE s >= :v", f"SELECT count(*) AS n FROM {tl} WHERE s >= '{sv}'", rec=True, params={"v": sv})]
        return r

    ops += qs("A.loaded")
    ops += [{"op": "reopen"}]
    ops += qs("B.reopen")
    ops += [{"op": "serve"}]
    ops += qs("C.served")
    ops += [{"op": "unserve"}]
    return ops


def run(n, seed, builds, jdks):
    import duckdb
    tag = f"dbl-{n}-s{seed}"
    ops = scenario(n, seed, tag)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
            for r in recs:
                if r.get("op") == "load" and r.get("failures"):
                    print("   LOAD FAILURES", r)
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(","), sys.argv[4].split(","))
