#!/usr/bin/env bash
# REMOVE WHEN: the sql-temporal candidates are filed or dropped.
# Full rerun, about 6 min on cores 12-15 (scratch in ~/build-scratch/sql-temporal/).  Needs docker (eclipse-temurin:25-jdk, :21-jdk), uv, jars (LIB, default main a759246daa).
# Start with:  setsid nohup ./rerun.sh > log/rerun.log 2>&1 &
set -eu
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; mkdir -p out log
uv run --no-project python -I gen.py out/data.json out/queries.jsonl 4000 12     # 3000 rows E, 4000 queries, seeded
JDK=25 ./run_all.sh out/main                                                      # typed + idx + idxpost vs DuckDB
./mini.sh                                                                         # minimal cases on main/26.10.2 x JDK 25/21
uv run --no-project python -I summary.py
