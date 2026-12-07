# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Time-series lane document arm (ArcadeTS): a DOCUMENT type Point with a UNIQUE (host, ts) index, ts in epoch seconds, the lane's six statements over varied data."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from ts_scn import gen_points, q, std_windows, T0S, fnum


def doc_queries(prefix, wins_s, host="host_42", tx=False):
    ops = []
    P = lambda s: f"{prefix}.{s}"
    ops.append(q(P("q_last"), f"SELECT ts, uu FROM Point WHERE host='{host}' ORDER BY ts DESC LIMIT 1", f"SELECT ts, uu FROM p WHERE host='{host}' ORDER BY ts DESC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("q_last_absent"), "SELECT ts, uu FROM Point WHERE host='host_NOPE' ORDER BY ts DESC LIMIT 1", "SELECT ts, uu FROM p WHERE host='host_NOPE' ORDER BY ts DESC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("q_first"), f"SELECT ts, uu FROM Point WHERE host='{host}' ORDER BY ts ASC LIMIT 1", f"SELECT ts, uu FROM p WHERE host='{host}' ORDER BY ts ASC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("count"), "SELECT count(*) AS n FROM Point", "SELECT count(*) AS n FROM p", tx=tx))
    for n_ in (1, 5, 1000):
        for d in ("ASC", "DESC"):
            ops.append(q(P(f"topn[{d},{n_}]"), f"SELECT ts, uu FROM Point WHERE host='{host}' ORDER BY ts {d} LIMIT {n_}", f"SELECT ts, uu FROM p WHERE host='{host}' ORDER BY ts {d} LIMIT {n_}", ordered=True, tx=tx))
    for wi, (a, b) in enumerate(wins_s):
        w = f"{wi}[{a},{b}]"
        ops.append(q(P(f"q_range.{w}"), f"SELECT (ts - ts % 60) AS m, max(uu) AS v FROM Point WHERE host='{host}' AND ts >= {a} AND ts < {b} GROUP BY m ORDER BY m",
                     f"SELECT (ts - ts % 60) AS m, max(uu) AS v FROM p WHERE host='{host}' AND ts >= {a} AND ts < {b} GROUP BY m ORDER BY m", ordered=True, tx=tx))
        ops.append(q(P(f"q_range_between.{w}"), f"SELECT (ts - ts % 60) AS m, max(uu) AS v FROM Point WHERE host='{host}' AND ts BETWEEN {a} AND {b} GROUP BY m ORDER BY m",
                     f"SELECT (ts - ts % 60) AS m, max(uu) AS v FROM p WHERE host='{host}' AND ts BETWEEN {a} AND {b} GROUP BY m ORDER BY m", ordered=True, tx=tx))
        ops.append(q(P(f"q_global.{w}"), f"SELECT (ts - ts % 3600) AS h, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h",
                     f"SELECT (ts - ts % 3600) AS h, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h", ordered=True, tx=tx))
        ops.append(q(P(f"q_groupby.{w}"), f"SELECT host, (ts - ts % 3600) AS h, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY host, h ORDER BY host, h",
                     f"SELECT host, (ts - ts % 3600) AS h, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY host, h ORDER BY host, h", ordered=True, tx=tx))
        ops.append(q(P(f"q_high.{w}"), f"SELECT host, ts, uu FROM Point WHERE ts >= {a} AND ts < {b} AND uu > 90.0", f"SELECT host, ts, uu FROM p WHERE ts >= {a} AND ts < {b} AND uu > 90.0", tx=tx))
        ops.append(q(P(f"q_orderlimit.{w}"), f"SELECT (ts - ts % 3600) AS h, max(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h DESC LIMIT 5",
                     f"SELECT (ts - ts % 3600) AS h, max(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h DESC LIMIT 5", ordered=True, tx=tx))
        ops.append(q(P(f"host_ts_range.{w}"), f"SELECT count(*) AS n, sum(uu) AS s FROM Point WHERE host = '{host}' AND ts >= {a} AND ts <= {b}", f"SELECT count(*) AS n, sum(uu) AS s FROM p WHERE host = '{host}' AND ts >= {a} AND ts <= {b}", tx=tx))
        ops.append(q(P(f"host_in.{w}"), f"SELECT count(*) AS n FROM Point WHERE host IN ['{host}', 'host_1'] AND ts >= {a} AND ts < {b}", f"SELECT count(*) AS n FROM p WHERE host IN ('{host}', 'host_1') AND ts >= {a} AND ts < {b}", tx=tx))
    return ops


def scenario(kind, hosts, n_inst, seed, tag, buckets=3):
    fms = f"{W}/tsd-ms-{tag}.tsv"
    gen_points(kind, hosts, n_inst, seed, fms)
    fs = f"{W}/tsd-s-{tag}.tsv"
    with open(fms) as a, open(fs, "w") as b:
        for line in a:
            f = line.rstrip("\n").split("\t")
            b.write("\t".join([f[1], str(int(f[0]) // 1000)] + f[2:]) + "\n")
    wins = [(a // 1000, b // 1000) for a, b in std_windows()]
    names, kinds = ["host", "ts", "uu", "us", "ui"], "SLDDD"
    ops = [{"op": "fresh"}, {"op": "sql", "id": "ddl.t", "cmd": True, "text": f"CREATE DOCUMENT TYPE Point BUCKETS {buckets}"}]
    for c, t in (("host", "STRING"), ("ts", "LONG"), ("uu", "DOUBLE"), ("us", "DOUBLE"), ("ui", "DOUBLE")):
        ops.append({"op": "sql", "id": "ddl." + c, "cmd": True, "text": f"CREATE PROPERTY Point.{c} {t}"})
    ops.append({"op": "sql", "id": "ddl.idx", "cmd": True, "text": "CREATE INDEX ON Point (host, ts) UNIQUE"})
    ops.append({"op": "twin", "text": "CREATE TABLE p (host VARCHAR, ts BIGINT, uu DOUBLE, us DOUBLE, ui DOUBLE)"})
    ops.append({"op": "load", "type": "Point", "file": fs, "cols": kinds, "names": names, "mode": "sync", "commit": 10000})
    ops.append({"op": "load_twin", "twin_table": "p", "file": fs, "names": names, "twin_types": ["VARCHAR", "BIGINT", "DOUBLE", "DOUBLE", "DOUBLE"]})
    ops += doc_queries("A.loaded", wins)
    ops += doc_queries("A.loaded.tx", wins[:3], tx=True)
    # late arrivals, deletes, updates of the indexed ts, rollback
    rr = random.Random(seed + 5)
    ops.append(q("M1.ins", f"INSERT INTO Point SET host = 'host_0', ts = {T0S + 50 * 3600 + 5}, uu = 99.0, us = 1.0, ui = 1.0", f"INSERT INTO p VALUES ('host_0', {T0S + 50 * 3600 + 5}, 99.0, 1.0, 1.0)", rec=False, cmd=True))
    ops.append(q("M2.del", f"DELETE FROM Point WHERE host = 'host_1' AND ts < {T0S + 3600}", f"DELETE FROM p WHERE host = 'host_1' AND ts < {T0S + 3600}", rec=False, cmd=True))
    ops.append(q("M3.upd_ts", f"UPDATE Point SET ts = ts + 100000000 WHERE host = 'host_2' AND ts < {T0S + 600}", f"UPDATE p SET ts = ts + 100000000 WHERE host = 'host_2' AND ts < {T0S + 600}", rec=False, cmd=True))
    ops.append(q("M4.upd_uu", f"UPDATE Point SET uu = 100.0 WHERE ts = {T0S + 7200} AND host = 'host_3'", f"UPDATE p SET uu = 100.0 WHERE ts = {T0S + 7200} AND host = 'host_3'", rec=False, cmd=True))
    ops += doc_queries("B.after_dml", wins)
    ops += [{"op": "begin", "twin": "BEGIN"},
            q("R1.del", "DELETE FROM Point WHERE host = 'host_4'", "DELETE FROM p WHERE host = 'host_4'", rec=False, cmd=True),
            {"op": "rollback", "twin": "ROLLBACK"}]
    ops += doc_queries("C.after_rollback", wins[:4])
    ops += [{"op": "reopen"}]
    ops += doc_queries("D.reopen", wins)
    ops += [{"op": "serve"}]
    ops += doc_queries("E.served", wins)
    ops += [{"op": "unserve"}]
    return ops


def run(kind, hosts, n_inst, seed, builds, jdks):
    import duckdb
    tag = f"tsdoc-{kind}-h{hosts}-n{n_inst}-s{seed}"
    ops = scenario(kind, hosts, n_inst, seed, tag)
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
    run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(","), sys.argv[6].split(","))
