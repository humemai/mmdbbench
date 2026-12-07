#!/usr/bin/env bash
# Full rerun (about 45 min on cores 12-15, nice 10; scratch DBs in ~/build-scratch/sql-diff/).  Seeded: same data and query texts every time.
#   needs: docker image eclipse-temurin:25-jdk, jars in ~/build-scratch/jars-8bebc13f6b/arcadedb-lib (override with LIB=...), uv
set -eu
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; mkdir -p out log repro ~/build-scratch/sql-diff/work
uv run --no-project python -I gen_data.py out/data.json 7                        # 3000 rows T, 60 rows U
uv run --no-project python -I gen_queries.py out/data.json out/queries.jsonl 9000 12
./run_all.sh out/queries.jsonl out/main                                          # 7 ArcadeDB variants + DuckDB + SQLite, then compare.py

uv run --no-project python -I gen_data.py out/data_big.json 8 30000              # second, larger data set
uv run --no-project python -I gen_queries.py out/data_big.json out/queries_big.jsonl 5000 21
DATA=out/data_big.json ./run_all.sh out/queries_big.jsonl out/big

# shrink a sample of CANDIDATE / INDEX-SELF rows (3 shards) into repro/*.json, then re-check one repro
for k in 0 1 2; do taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with duckdb python -I minimize.py out/main.class.jsonl out/data.json repro $k/3 10 & done; wait
./repro.sh repro/CANDIDATE_q00140.json 2
