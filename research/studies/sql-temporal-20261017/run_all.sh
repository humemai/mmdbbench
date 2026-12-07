#!/usr/bin/env bash
# REMOVE WHEN: the sql-temporal candidates are filed or dropped.
# run_all.sh PREFIX  (default out/main): ArcadeDB typed, idx, idxpost (one container at a time, cores 12-15), DuckDB, compare.   env: LIB JDK
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; P=${1:-out/main}; D=${DATA:-out/data.json}; Q=${QUERIES:-out/queries.jsonl}
for v in typed:arct idx:arci idxpost:arcp; do
  NAME=std-tmp-${v%:*}-$$ ./arc.sh ${v%:*} /s/work/db-${v%:*}-${JDK:-25} /w/$D /w/$Q /w/$P.${v#*:}.jsonl > "$P.${v#*:}.log" 2>&1
done
taskset -c 12-15 nice -n 10 uv run --no-project --with duckdb python -I run_duck.py "$D" "$Q" "$P.duck.jsonl" > "$P.duck.log" 2>&1
uv run --no-project python -I compare.py "$Q" "$P" > "$P.counts.txt" 2>&1; cat "$P.counts.txt"
echo finished > "$P.done"
