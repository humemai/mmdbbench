"""Answers while the maintenance scheduler compacts: load a native TIMESERIES type and, with no pause, run the lane's aggregates on two threads for N seconds
(the compaction runs every 60 s). Every run of a query must return the same answer, equal to DuckDB's."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
import ts_scn
from ts_scn import q, B, HOUR, T0, HOST, std_windows


def stress_op(id_, windows, seconds, host=HOST, threads=2):
    a, b = windows[0]
    a2, b2 = windows[2]
    Q = []   # (arcade, duck, ordered)
    Q.append(("SELECT count(*) AS n FROM Point", "SELECT count(*) AS n FROM p", False))
    Q.append((f"SELECT ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h", f"SELECT {B(HOUR)} AS h, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h", True))
    Q.append((f"SELECT ts.timeBucket('1m', ts) AS m, max(uu) AS v FROM Point WHERE host = '{host}' AND ts >= {a} AND ts < {a + HOUR} GROUP BY m ORDER BY m", f"SELECT {B(60000)} AS m, max(uu) AS v FROM p WHERE host = '{host}' AND ts >= {a} AND ts < {a + HOUR} GROUP BY m ORDER BY m", True))
    Q.append((f"SELECT ts.timeBucket('45m', ts) AS t, count(*) AS c, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi FROM Point WHERE ts >= {a2} AND ts < {b2} GROUP BY t ORDER BY t",
              f"SELECT {B(2700000)} AS t, count(*) AS c, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi FROM p WHERE ts >= {a2} AND ts < {b2} GROUP BY t ORDER BY t", True))
    Q.append((f"SELECT host, ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY host, h ORDER BY host, h", f"SELECT host, {B(HOUR)} AS h, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY host, h ORDER BY host, h", True))
    Q.append((f"SELECT host, ts, uu FROM Point WHERE ts >= {a} AND ts < {b} AND uu > 90.0", f"SELECT host, ts, uu FROM p WHERE ts >= {a} AND ts < {b} AND uu > 90.0", False))
    Q.append((f"SELECT ts, uu FROM Point WHERE host = '{host}' ORDER BY ts DESC LIMIT 1", f"SELECT ts, uu FROM p WHERE host = '{host}' ORDER BY ts DESC LIMIT 1", True))
    Q.append((f"SELECT count(*) AS n, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi, avg(us) AS u FROM Point WHERE ts >= {a2} AND ts < {b2}", f"SELECT count(*) AS n, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi, avg(us) AS u FROM p WHERE ts >= {a2} AND ts < {b2}", False))
    return {"op": "stress", "id": id_, "seconds": seconds, "threads": threads, "keep": 100, "texts": [x[0] for x in Q], "twins": [x[1] for x in Q], "ordered": [x[2] for x in Q], "unordered": [not x[2] for x in Q]}


def scenario(kind, hosts, n_inst, seed, tag, seconds):
    f = f"{ts_scn.W}/ts-{tag}.tsv"
    n = ts_scn.gen_points(kind, hosts, n_inst, seed, f)
    wins = std_windows()
    ops = [{"op": "fresh"},
           {"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4 COMPACTION_INTERVAL 1 HOURS"},
           {"op": "twin", "text": "CREATE TABLE p (ts BIGINT, host VARCHAR, uu DOUBLE, us DOUBLE, ui DOUBLE)"},
           {"op": "loadts", "type": "Point", "file": f, "cols": "LSDDD", "chunk": 100000, "primitive": True},
           {"op": "load_twin", "twin_table": "p", "file": f, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]},
           stress_op("S1.during_compaction", wins, seconds),
           {"op": "settle", "type": "Point", "maxs": 120},
           stress_op("S2.after_settle", wins, 10)]
    return ops


def run(kind, hosts, n_inst, seed, seconds, builds, jdks):
    import duckdb
    tag = f"stress-{kind}-h{hosts}-n{n_inst}-s{seed}"
    ops = scenario(kind, hosts, n_inst, seed, tag, seconds)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag, timeout=3000)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
            for r in recs:
                if r.get("op") == "settle":
                    print("   settle", r)
            duck = duckdb.connect()
            check_stress(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6].split(","), sys.argv[7].split(","))
