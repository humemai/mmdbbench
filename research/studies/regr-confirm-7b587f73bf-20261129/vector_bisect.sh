#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. vector_bisect.sh OUT SHA [SHA ...]: bisect the vector index
# build slowdown with the sweep's WatchProbe.java "vector 20000" (JDK 25, rounds 0..4): the 11-19 build (m1119), the given
# commits (built here when missing) and the sweep's B, scored against m1119.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); T=$HOME/build-scratch/tb-lib; B=$HOME/build-scratch
SWEEP=$R/regression-sweep-7b587f73bf-laptop-20261128-full
O=$1; shift
bash "$H/build_arms.sh" "$@" > "$H/$O.build.log" 2>&1 || { echo "build failed, see $O.build.log"; exit 1; }
ARMS=(m1119=$B/jars-964f2838e1/arcadedb-lib); LABELS=()
for s in "$@"; do ARMS+=("c$s=$T/$s/arcadedb-lib"); LABELS+=("c$s"); done
ARMS+=(B=$T/7b587f73bf/arcadedb-lib); LABELS+=(B)
PARGS="vector 20000" bash "$H/confirm.sh" "$H/$O" "$SWEEP/WatchProbe.java" 25 4 "${ARMS[@]}" || exit 1
python3 -I "$H/score_confirm.py" "$H/$O" m1119 "${LABELS[@]}" > "$H/$O.score.txt" 2>&1
grep -A0 -E '^== vector-index-build:' "$H/$O.score.txt"
echo "ALLDONE $O"
