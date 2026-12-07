#!/usr/bin/env bash
# REMOVE WHEN: the 58e00054b1 differential rerun is read
# copy of rerun.sh: LIB=jars-58e00054b1, outputs in out-58e00054b1/; minimize/repro steps dropped (they write repro/)
set -eu
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; O=out-58e00054b1; mkdir -p $O log ~/build-scratch/sql-diff/work
export LIB=$HOME/build-scratch/jars-58e00054b1/arcadedb-lib
uv run --no-project python -I gen_data.py $O/data.json 7
uv run --no-project python -I gen_queries.py $O/data.json $O/queries.jsonl 9000 12
DATA=$O/data.json ./run_all.sh $O/queries.jsonl $O/main
uv run --no-project python -I gen_data.py $O/data_big.json 8 30000
uv run --no-project python -I gen_queries.py $O/data_big.json $O/queries_big.jsonl 5000 21
DATA=$O/data_big.json ./run_all.sh $O/queries_big.jsonl $O/big
