# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Native time series: several small append rounds, each sealed by an explicit TimeSeriesEngine.compactAll() (one small block per shard per pass), then mergeSmallBlocks() (#8794),
reopen, more rounds. After each step the lane's aggregates, the bucket-width shapes and the predicate shapes against DuckDB: block statistics must survive compaction and merging."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
import ts_scn
from ts_scn import fnum, T0, HOUR, native_queries, shape_queries, std_windows


def scenario(rounds, per_round, hosts, seed, tag, hours=4, min_saved=1):
    rr = random.Random(seed)
    wins = std_windows(hours=hours)
    ops = [{"op": "fresh"},
           {"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4 COMPACTION_INTERVAL 1 HOURS"},
           {"op": "twin", "text": "CREATE TABLE p (ts BIGINT, host VARCHAR, uu DOUBLE, us DOUBLE, ui DOUBLE)"}]

    def add_round(r):
        f = f"{W}/merge-{tag}-r{r}.tsv"
        with open(f, "w") as fh:
            for _ in range(per_round):
                fh.write("\t".join(fnum(v) for v in [T0 + rr.randrange(0, hours * 3600) * 1000 + rr.choice((0, 0, 0, 250, 999)), f"host_{rr.randrange(hosts)}", float(rr.randrange(0, 101)), float(rr.randrange(0, 101)), float(rr.randrange(0, 101))]) + "\n")
        return [{"op": "loadts", "type": "Point", "file": f, "cols": "LSDDD", "chunk": 100000, "primitive": True},
                {"op": "load_twin", "twin_table": "p", "file": f, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]}]

    for r in range(rounds):
        ops += add_round(r)
        ops.append({"op": "ts_compact", "type": "Point", "id": f"compact.r{r}"})
        if r in (1, rounds // 2):
            ops += native_queries(f"R{r}.compacted", wins, dups=True, host="host_3")
            ops += shape_queries(f"R{r}.compacted", wins, host="host_3", forms_for=(0, 2), intervals=("1m", "7m", "45m", "1h", "90m", "2h"))
    ops += native_queries("F.before_merge", wins, dups=True, host="host_3")
    ops += shape_queries("F.before_merge", wins, host="host_3", forms_for=(0, 2), intervals=("1m", "7m", "45m", "1h", "90m", "2h"))
    ops.append({"op": "ts_merge", "type": "Point", "id": "merge1", "minSaved": min_saved})
    ops += native_queries("G.merged", wins, dups=True, host="host_3")
    ops += shape_queries("G.merged", wins, host="host_3", forms_for=(0, 2), intervals=("1m", "7m", "45m", "1h", "90m", "2h"))
    ops.append({"op": "reopen"})
    ops += native_queries("H.reopen", wins, dups=True, host="host_3")
    for r in range(rounds, rounds + 3):
        ops += add_round(r)
        ops.append({"op": "ts_compact", "type": "Point", "id": f"compact.r{r}"})
    ops.append({"op": "ts_merge", "type": "Point", "id": "merge2", "minSaved": min_saved})
    ops += native_queries("I.merged2", wins, dups=True, host="host_3")
    ops += shape_queries("I.merged2", wins, host="host_3", forms_for=(0, 2, 3), intervals=("1m", "7m", "45m", "1h", "90m", "2h"))
    ops.append({"op": "reopen"})
    ops += native_queries("J.reopen2", wins, dups=True, host="host_3")
    ops.append({"op": "serve"})
    ops += native_queries("K.served", wins, dups=True, host="host_3")
    ops.append({"op": "unserve"})
    return ops


def run(rounds, per_round, hosts, seed, builds, jdks, min_saved=1):
    import duckdb
    tag = f"merge-r{rounds}-n{per_round}-h{hosts}-s{seed}-m{min_saved}"
    ops = scenario(rounds, per_round, hosts, seed, tag, min_saved=min_saved)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
            for r in recs:
                if r.get("op") in ("ts_compact", "ts_merge"):
                    print("   ", r["id"], r["blocks"], "total", r["total"])
            duck = duckdb.connect()
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(","), sys.argv[6].split(","), int(sys.argv[7]) if len(sys.argv) > 7 else 1)
