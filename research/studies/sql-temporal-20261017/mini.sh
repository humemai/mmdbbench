#!/usr/bin/env bash
# REMOVE WHEN: the sql-temporal candidates are filed or dropped.
# mini.sh: the minimal cases on 4 combinations (main/26.10.2 x JDK 25/21), typed and idx, one container at a time on cores 12-15, then DuckDB + summary table.
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; mkdir -p out/mini
for b in main:$HOME/build-scratch/jars-a759246daa/arcadedb-lib rel:$HOME/build-scratch/jars-e5040d0339/arcadedb-lib; do for j in 25 21; do for v in typed idx; do
  LIB=${b#*:} JDK=$j NAME=std-mini-${b%%:*}-$j-$v-$$ ./arc.sh $v /s/work/mini-${b%%:*}-$j-$v /w/mini/data.json /w/mini/queries.jsonl /w/out/mini/${b%%:*}-jdk$j-$v.jsonl > out/mini/${b%%:*}-jdk$j-$v.log 2>&1
done; done; done
taskset -c 12-15 nice -n 10 uv run --no-project --with duckdb python -I run_duck.py mini/data.json mini/queries.jsonl out/mini/duck.jsonl > out/mini/duck.log 2>&1
uv run --no-project python -I mini_table.py > out/mini/table.txt; cat out/mini/table.txt
