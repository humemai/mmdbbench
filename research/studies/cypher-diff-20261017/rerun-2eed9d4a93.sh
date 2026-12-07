#!/usr/bin/env bash
# REMOVE WHEN: the 2eed9d4a93 differential rerun is read
# copy of rerun.sh: LIB=jars-2eed9d4a93, outputs in out-2eed9d4a93/, repro loop dropped (it would overwrite repro/*.result.json)
set -eu
export LIB=$HOME/build-scratch/jars-2eed9d4a93/arcadedb-lib
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"; mkdir -p out-2eed9d4a93 "$S"/{data,arc-db,work}
[ -f out-2eed9d4a93/ridmap.jsonl ] || cp out/ridmap.jsonl out-2eed9d4a93/ridmap.jsonl
uv run --no-project python gen_data.py "$S/data"
rm -rf "$S/arc-db"; mkdir -p "$S/arc-db"; rmdir "$S/arc-db"; ./arc.sh build /s/arc-db /s/data
./neo_up.sh; sleep 30
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with neo4j==6.3.1 python run_neo4j.py build "$S/data"
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with ladybug==0.21.2 python run_ladybug.py build "$S/data" "$S/work/lb.db"
G="uv run --no-project python gen_queries.py $S/data"
$G out-2eed9d4a93/queries.jsonl 5200 17; $G out-2eed9d4a93/queries_sem.jsonl 5000 29 sem
$G out-2eed9d4a93/queries_x.jsonl 3000 31 x; $G out-2eed9d4a93/queries_b2.jsonl 5200 101 base; $G out-2eed9d4a93/queries_s2.jsonl 5000 202 sem
python3 - <<'PY'      # drop texts already in the first two sets, then concatenate into the "r2" set
import json
seen = {json.loads(l)['q'] for f in ('out-2eed9d4a93/queries.jsonl', 'out-2eed9d4a93/queries_sem.jsonl') for l in open(f)}
with open('out-2eed9d4a93/queries_r2.jsonl', 'w') as o:
    for f in ('queries_b2', 'queries_s2', 'queries_x'):
        for l in open(f'out-2eed9d4a93/{f}.jsonl'):
            r = json.loads(l)
            if r['q'] not in seen: seen.add(r['q']); o.write(l)
PY
$G out-2eed9d4a93/queries_y.jsonl 4000 77 y
cp out-2eed9d4a93/ridmap.jsonl "$S/work/_q.jsonl"; ./arc.sh run /s/arc-db /s/work/_q.jsonl /s/work/_r.jsonl >/dev/null 2>&1; cp "$S/work/_r.jsonl" out-2eed9d4a93/ridmap.arc.jsonl
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  ./run_engines.sh out-2eed9d4a93/${p#*:}.jsonl out-2eed9d4a93/${p%:*}; uv run --no-project python compare.py out-2eed9d4a93/${p#*:}.jsonl out-2eed9d4a93/${p%:*} -v
done
