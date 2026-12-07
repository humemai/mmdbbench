#!/usr/bin/env bash
# run_all.sh [JDKS] : the whole study in one go (use the per-line queue form in README-queue.txt instead when the lane should interleave).
#   head: compactor tests + MergeCheck + full jvector-tests, base: compactor tests (+ full when BASE_FULL=1), for each JDK.
# Env: JDKS (default "21 25"), CPUS (default 8,9), BASE_FULL=1, MC_* (MergeCheck sizes). Output: ~/build-scratch/jvector-777/out/*/summary.txt and ~/build-scratch/jvector-777/RESULTS.txt
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
ROOT=$HOME/build-scratch/jvector-777
bash "$H/checkout.sh" || exit $?
HEAD_SHA=$(cat "$ROOT/HEAD_SHA"); BASE_SHA=$(cat "$ROOT/BASE_SHA")
export CPUS=${CPUS:-8,9}
JDKS=${JDKS:-"21 25"}
worst=0
: > "$ROOT/RESULTS.txt"
for jdk in $JDKS; do
  PHASES="compactor mergecheck full" bash "$H/build_test.sh" "$jdk" "$HEAD_SHA" || { rc=$?; [ "$rc" -gt "$worst" ] && worst=$rc; }
  PHASES="compactor${BASE_FULL:+ full}" bash "$H/build_test.sh" "$jdk" "$BASE_SHA" || { rc=$?; [ "$rc" -gt "$worst" ] && worst=$rc; }
done
for d in "$ROOT"/out/*/; do case $d in *.prev-*) continue;; esac; echo "=== $(basename "$d")" >> "$ROOT/RESULTS.txt"; cat "$d/summary.txt" >> "$ROOT/RESULTS.txt" 2>/dev/null; done
cat "$ROOT/RESULTS.txt"
exit "$worst"
