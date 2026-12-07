#!/usr/bin/env bash
# Full rerun (about 15 min on cores 12-15): data -> 3 engines -> 4 query sets -> compare.  Seeded, so the query texts are identical.
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"; mkdir -p out "$S"/{data,arc-db,work}
uv run --no-project python gen_data.py "$S/data"
rm -rf "$S/arc-db"; mkdir -p "$S/arc-db"; rmdir "$S/arc-db"; ./arc.sh build /s/arc-db /s/data
./neo_up.sh; sleep 30
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with neo4j==6.3.1 python run_neo4j.py build "$S/data"
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with ladybug==0.21.2 python run_ladybug.py build "$S/data" "$S/work/lb.db"
G="uv run --no-project python gen_queries.py $S/data"
$G out/queries.jsonl 5200 17; $G out/queries_sem.jsonl 5000 29 sem
$G out/queries_x.jsonl 3000 31 x; $G out/queries_b2.jsonl 5200 101 base; $G out/queries_s2.jsonl 5000 202 sem
python3 - <<'PY'      # drop texts already in the first two sets, then concatenate into the "r2" set
import json
seen = {json.loads(l)['q'] for f in ('out/queries.jsonl', 'out/queries_sem.jsonl') for l in open(f)}
with open('out/queries_r2.jsonl', 'w') as o:
    for f in ('queries_b2', 'queries_s2', 'queries_x'):
        for l in open(f'out/{f}.jsonl'):
            r = json.loads(l)
            if r['q'] not in seen: seen.add(r['q']); o.write(l)
PY
$G out/queries_y.jsonl 4000 77 y
cp out/ridmap.jsonl "$S/work/_q.jsonl"; ./arc.sh run /s/arc-db /s/work/_q.jsonl /s/work/_r.jsonl >/dev/null 2>&1; cp "$S/work/_r.jsonl" out/ridmap.arc.jsonl
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  ./run_engines.sh out/${p#*:}.jsonl out/${p%:*}; uv run --no-project python compare.py out/${p#*:}.jsonl out/${p%:*} -v
done
# minimized reproductions (each wipes the Neo4j database; rebuild it with run_neo4j.py build before another main run)
for r in repro/*.json; do case $r in *.result.json) ;; *) ./repro.sh "$r" 2;; esac; done
