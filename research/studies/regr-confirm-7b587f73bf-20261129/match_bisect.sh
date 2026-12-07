#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. match_bisect.sh: the SQL MATCH slowdown pinned to upstream #11501.
# 1. builds the parent 77dc93d5b3 locally with the same template library as the other arms, 2. the sweep's TraverseCost.java
# (200000 vertices, degree 5, 100 starts) on rel, parent, merge, main, rounds 0..7, 3. SqlMatchWhile.java on the same arms.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); SWEEP=$R/regression-sweep-7b587f73bf-laptop-20261128-full; T=$HOME/build-scratch/tb-lib
export TEMPLATE_LIB=$HOME/build-scratch/jars-964f2838e1/arcadedb-lib
NEED_GB=7 JOB_MEM_GB=8 bash "$R/../tools/quiet_build.sh" bash "$SWEEP/build.sh" 77dc93d5b3 || { echo "BUILD FAILED"; exit 1; }
ARMS=(rel=$T/0f3bb2238c/arcadedb-lib parent=$T/77dc93d5b3/arcadedb-lib merge=$T/8964e4f3ce/arcadedb-lib main=$T/185333f068/arcadedb-lib)
PARGS="200000 5 100" bash "$H/confirm.sh" "$H/final-traverse-jdk25" "$R/traverse-cost/TraverseCost.java" 25 7 "${ARMS[@]}" || exit 1
bash "$H/confirm.sh" "$H/final-match-jdk25" "$H/SqlMatchWhile.java" 25 7 "${ARMS[@]}" || exit 1
python3 -I "$H/score_confirm.py" "$H/final-traverse-jdk25" parent merge main rel > "$H/final-traverse-jdk25.score.txt" 2>&1
python3 -I "$H/score_confirm.py" "$H/final-match-jdk25" parent merge main rel > "$H/final-match-jdk25.score.txt" 2>&1
echo "ALLDONE match_bisect"
