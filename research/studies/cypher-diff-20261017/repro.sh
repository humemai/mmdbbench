#!/usr/bin/env bash
# repro.sh SPEC.json [REPS]   runs the spec (fresh empty DB per engine, setup, queries) REPS times (default 2)
# -> SPEC.result.json = {"arc":[reps...],"neo":[...],"lad":[...]}   (per rep: list of per-query results; arc results carry "raw" Java values)
# NOTE: wipes the Neo4j database (it holds the main-run dataset); rebuild with: run_neo4j.py build
set -u
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff
SP=$(readlink -f "$1"); B=${SP%.json}; REPS=${2:-2}
"$F/neo_up.sh" >/dev/null
rm -f "$B".tmp.*
for i in $(seq 1 $REPS); do
  "$F/arc.sh" repro /s/arc-repro "/w/${SP#$F/}" "/w/${B#$F/}.tmp.arc$i.json" >/dev/null 2>&1
  taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with neo4j==6.3.1 python "$F/run_neo4j.py" repro "$SP" "$B.tmp.neo$i.json" >/dev/null 2>&1
  taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with ladybug==0.21.2 python "$F/run_ladybug.py" repro "$SP" "$B.tmp.lad$i.json" >/dev/null 2>&1
done
python3 - "$B" "$REPS" <<'PY'
import json, sys, glob
b, reps = sys.argv[1], int(sys.argv[2]); out = {}
for e in ("arc", "neo", "lad"):
    out[e] = []
    for i in range(1, reps + 1):
        try: out[e].append(json.load(open(f"{b}.tmp.{e}{i}.json")))
        except Exception as ex: out[e].append(f"missing: {ex}")
json.dump(out, open(b + ".result.json", "w"), ensure_ascii=False, indent=1)
spec = json.load(open(b + ".json"))
for qi, q in enumerate(spec["queries"]):
    print("Q:", q)
    for e in out:
        for r in out[e][:1]:
            x = r[qi] if isinstance(r, list) and qi < len(r) else r
            same = all(json.dumps(rr[qi].get("rows", rr[qi].get("err")), sort_keys=True) == json.dumps(out[e][0][qi].get("rows", out[e][0][qi].get("err")), sort_keys=True) for rr in out[e] if isinstance(rr, list))
            print(f"   {e}: {json.dumps(x.get('rows', x.get('err')), ensure_ascii=False)[:260]}  [stable over {reps} runs: {same}]")
            if e == "arc" and isinstance(x, dict) and "raw" in x: print("        raw:", json.dumps(x["raw"], ensure_ascii=False)[:200])
PY
rm -f "$B".tmp.*
