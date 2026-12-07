#!/usr/bin/env bash
# Copy of rerun.sh + mini.sh for main ea180479d7: LIB=jars-ea180479d7, outputs in out-ea180479d7/ (baseline out/ untouched). Same seeded gen.py args (4000 queries, seed 12). mini: main combos only (JDK 25, 21).
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; O=out-ea180479d7; mkdir -p $O/mini log
export LIB=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib
uv run --offline --no-project python -I gen.py $O/data.json $O/queries.jsonl 4000 12
JDK=25 DATA=$O/data.json QUERIES=$O/queries.jsonl ./run_all.sh $O/main
for j in 25 21; do for v in typed idx; do
  JDK=$j NAME=std-mini-ea180479d7-$j-$v-$$ ./arc.sh $v /s/work/mini-ea180479d7-$j-$v /w/mini/data.json /w/mini/queries.jsonl /w/$O/mini/main-jdk$j-$v.jsonl > $O/mini/main-jdk$j-$v.log 2>&1
done; done
taskset -c 12-15 nice -n 10 uv run --offline --no-project --with duckdb python -I run_duck.py mini/data.json mini/queries.jsonl $O/mini/duck.jsonl > $O/mini/duck.log 2>&1
sed "s#out/mini#$O/mini#g" mini_table.py > $O/mini_table.py; uv run --offline --no-project python -I $O/mini_table.py > $O/mini/table.txt 2>&1
sed "s#out/#$O/#g" summary.py > $O/summary.py; uv run --offline --no-project python -I $O/summary.py > /dev/null 2>&1
echo sql-temporal-done
