# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""DECIMAL sums and averages over many rows (the angle 'DECIMAL rounding in SUM and AVG over millions of rows'): the lane stores DOUBLE, but TPC-H's own columns are DECIMAL(15,2)."""
import sys, os, random
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from docs_scn import q


def scenario(n, seed, tag):
    r = np.random.default_rng(seed)
    f = f"{W}/dec-{tag}.tsv"
    with open(f, "w") as fh:
        for i in range(n):
            g = int(r.integers(0, 7))
            price = f"{int(r.integers(90000, 10500000)) / 100:.2f}"
            disc = f"{int(r.integers(0, 11)) / 100:.2f}"
            big = f"{int(r.integers(1, 10**12))}.{int(r.integers(0, 10**6)):06d}"
            fh.write(f"{i}\t{g}\t{price}\t{disc}\t{big}\n")
    ops = [{"op": "fresh"}, {"op": "sql", "id": "ddl.t", "cmd": True, "text": "CREATE DOCUMENT TYPE D BUCKETS 3"}]
    for nm, ty in (("id", "LONG"), ("g", "LONG"), ("price", "DECIMAL"), ("disc", "DECIMAL"), ("big", "DECIMAL")):
        ops.append({"op": "sql", "id": "ddl." + nm, "cmd": True, "text": f"CREATE PROPERTY D.{nm} {ty}"})
    ops.append({"op": "twin", "text": "CREATE TABLE d (id BIGINT, g BIGINT, price DECIMAL(18,2), disc DECIMAL(18,2), big DECIMAL(38,6))"})
    ops.append({"op": "load", "type": "D", "file": f, "cols": "LLMMM", "names": ["id", "g", "price", "disc", "big"], "mode": "async", "par": 3})
    ops.append({"op": "load_twin", "twin_table": "d", "file": f, "names": ["id", "g", "price", "disc", "big"], "twin_types": ["BIGINT", "BIGINT", "DECIMAL(18,2)", "DECIMAL(18,2)", "DECIMAL(38,6)"]})
    for ph, pre in (("A", None), ("B", "reopen")):
        if pre:
            ops.append({"op": pre})
        P = lambda s: f"{ph}.{s}"
        ops += [
            q(P("sum_price"), "SELECT sum(price) AS s, count(*) AS n FROM D", "SELECT sum(price) AS s, count(*) AS n FROM d"),
            q(P("avg_price"), "SELECT avg(price) AS a FROM D", "SELECT avg(price) AS a FROM d"),
            q(P("sum_big"), "SELECT sum(big) AS s FROM D", "SELECT sum(big) AS s FROM d"),
            q(P("avg_big"), "SELECT avg(big) AS a FROM D", "SELECT avg(big) AS a FROM d"),
            q(P("avg_disc"), "SELECT avg(disc) AS a, min(disc) AS lo, max(disc) AS hi FROM D", "SELECT avg(disc) AS a, min(disc) AS lo, max(disc) AS hi FROM d"),
            q(P("sum_prod"), "SELECT sum(price * (1 - disc)) AS s FROM D", "SELECT sum(price * (1 - disc)) AS s FROM d"),
            q(P("group_avg"), "SELECT g, avg(price) AS a, sum(price) AS s, count(*) AS n FROM D GROUP BY g ORDER BY g", "SELECT g, avg(price) AS a, sum(price) AS s, count(*) AS n FROM d GROUP BY g ORDER BY g", ordered=True),
            q(P("group_avg_disc"), "SELECT g, avg(disc) AS a FROM D GROUP BY g ORDER BY g", "SELECT g, avg(disc) AS a FROM d GROUP BY g ORDER BY g", ordered=True),
            q(P("between_disc"), "SELECT count(*) AS n, sum(price) AS s FROM D WHERE disc BETWEEN 0.05 AND 0.07", "SELECT count(*) AS n, sum(price) AS s FROM d WHERE disc BETWEEN 0.05 AND 0.07"),
            q(P("ge_disc"), "SELECT count(*) AS n FROM D WHERE disc >= 0.05", "SELECT count(*) AS n FROM d WHERE disc >= 0.05"),
            q(P("eq_disc"), "SELECT count(*) AS n FROM D WHERE disc = 0.06", "SELECT count(*) AS n FROM d WHERE disc = 0.06"),
            q(P("minmax_big"), "SELECT min(big) AS lo, max(big) AS hi FROM D", "SELECT min(big) AS lo, max(big) AS hi FROM d"),
        ]
    return ops


def run(n, seed, builds, jdks):
    import duckdb
    tag = f"dec-{n}-s{seed}"
    ops = scenario(n, seed, tag)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
            duck = duckdb.connect()
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(","), sys.argv[4].split(","))
