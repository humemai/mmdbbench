#!/usr/bin/env bash
# run_engines.sh QUERIES.jsonl OUTPREFIX   -> OUTPREFIX.{arc,neo,lad}.jsonl   (all engines on cores 12-15, nice 10)
set -u
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff
Q=$(readlink -f "$1"); P=$2
cp "$Q" "$S/work/_q.jsonl"
"$F/neo_up.sh" >/dev/null
"$F/arc.sh" run /s/arc-db /s/work/_q.jsonl /s/work/_arc.jsonl > "$P.arc.log" 2>&1; cp "$S/work/_arc.jsonl" "$P.arc.jsonl"
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with neo4j==6.3.1 python "$F/run_neo4j.py" run "$Q" "$P.neo.jsonl" > "$P.neo.log" 2>&1
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with ladybug==0.21.2 python "$F/run_ladybug.py" run "$S/work/lb.db" "$Q" "$P.lad.jsonl" > "$P.lad.log" 2>&1
echo finished > "$P.done"
