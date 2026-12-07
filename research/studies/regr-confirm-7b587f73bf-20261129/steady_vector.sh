#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. steady_vector.sh: 1. do the sweep's short SQL and openCypher
# index figures hold once warmed up (SqlRangeSteady.java: 26.11.1, sweep B, current main; JDK 25, rounds 0..5)? 2. where does the
# vector index build slowdown sit (the sweep's WatchProbe.java "vector 20000" on 26.11.1, 11-12, 11-19, sweep B; rounds 0..6)?
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); T=$HOME/build-scratch/tb-lib; B=$HOME/build-scratch
SWEEP=$R/regression-sweep-7b587f73bf-laptop-20261128-full
bash "$H/confirm.sh" "$H/steady-sql-jdk25" "$H/SqlRangeSteady.java" 25 5 rel=$T/0f3bb2238c/arcadedb-lib B=$T/7b587f73bf/arcadedb-lib main=$T/185333f068/arcadedb-lib || exit 1
python3 -I "$H/score_confirm.py" "$H/steady-sql-jdk25" rel B main > "$H/steady-sql-jdk25.score.txt" 2>&1
echo "$(date +%T) steady sql scored"
PARGS="vector 20000" bash "$H/confirm.sh" "$H/confirm-vector-jdk25" "$SWEEP/WatchProbe.java" 25 6 rel=$T/0f3bb2238c/arcadedb-lib m1112=$B/jars-e0c278a054/arcadedb-lib m1119=$B/jars-964f2838e1/arcadedb-lib B=$T/7b587f73bf/arcadedb-lib || exit 1
python3 -I "$H/score_confirm.py" "$H/confirm-vector-jdk25" rel m1112 m1119 B > "$H/confirm-vector-jdk25.score.txt" 2>&1
echo "ALLDONE steady_vector"
