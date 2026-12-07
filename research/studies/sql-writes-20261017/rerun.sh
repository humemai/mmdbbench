#!/usr/bin/env bash
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
# Full rerun (about 5 min for the generated set + 4 min per extra build on cores 12-15, nice 10; scratch in ~/build-scratch/sql-writes).  Needs: docker image eclipse-temurin:25-jdk (and :21-jdk), uv, jars of a759246daa (main) and e5040d0339 (26.10.2).
# Starts only containers named swd-arc-<pid>-<n> (--rm), listed in out/containers.txt; stop only those by exact name.
set -eu
cd "$(dirname "$0")"; mkdir -p out
python3 -I gen_cases.py gen out/w2.jsonl 4500 20261017
./run_all.sh out/w2.jsonl out/w2                    # ArcadeDB main/JDK25 x {no index, indexes} x {exception propagates, exception caught in the transaction}, DuckDB, SQLite, compare
python3 -I shrink_w.py sigs out/w2.jsonl out/w2 > out/w2.sigs.txt; python3 -I fam_w.py out/w2.jsonl out/w2 > out/w2.fam.txt
python3 -I gen_cases.py manual final_cases.json out/final.jsonl   # hand-minimised cases (fresh database per case: FRESH=1)
FRESH=1 QTMO=4 ./run_all.sh out/final.jsonl out/final
FRESH=1 QTMO=4 ./run_builds.sh out/final.jsonl out/final   # main/JDK21, 26.10.2/JDK25, 26.10.2/JDK21
python3 -I summary.py
