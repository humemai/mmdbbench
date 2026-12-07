"""Does schema:types tell the truth about the compaction state the lane's settle() waits on? After a load, every few seconds: the engine's own mutable and sealed sample counts
(schema:types) against count(*) of the type, until the maintenance scheduler has compacted."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
import ts_scn


def run(kind, hosts, n_inst, seed, builds, jdks):
    tag = f"tsstate-{kind}-h{hosts}-n{n_inst}-s{seed}"
    f = f"{W}/ts-{tag}.tsv"
    n = ts_scn.gen_points(kind, hosts, n_inst, seed, f)
    ops = [{"op": "fresh"},
           {"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4 COMPACTION_INTERVAL 1 HOURS"},
           {"op": "loadts", "type": "Point", "file": f, "cols": "LSDDD", "chunk": 100000, "primitive": True}]
    for i in range(16):
        ops += [{"op": "tsstate", "type": "Point", "id": f"t{i:02d}"}, {"op": "sleep", "ms": 10000}]
    ops += [{"op": "settle", "type": "Point", "maxs": 120}, {"op": "tsstate", "type": "Point", "id": "final"}]
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag, timeout=3000)
            print(f"== {tag} {b} jdk{j} {el:.0f}s expected samples {n}")
            first = True
            for r in recs:
                if r.get("op") != "tsstate":
                    continue
                row = json.loads(r["row"]) if r["row"] != "null" else {}
                shards = row.get("shards") or []
                if isinstance(shards, str):
                    shards = json.loads(shards)
                def tot(key):
                    return sum(int(s.get(key, 0) or 0) for s in shards if isinstance(s, dict))
                keys = sorted({k for s in shards if isinstance(s, dict) for k in s})
                if first:
                    print("   shard fields:", keys)
                    first = False
                ms, ss = tot("mutableSamples"), tot("sealedSamples")
                print(f"   {r['id']}: count(*)={r['count']} mutable={ms} sealed={ss} mutable+sealed={ms+ss} {'OK' if ms+ss == r['count'] == n else 'MISMATCH'}")


if __name__ == "__main__":
    run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(","), sys.argv[6].split(","))
