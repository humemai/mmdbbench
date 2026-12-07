#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. run_repro.sh [OUTDIR]: FUNCTIONAL run of the repro drafts (they compile,
# run, and the answers agree), not a timing. Only the clusters not filed upstream: 1c (RangeAggWarmup) and 2 (SqlPointLookupCold): run1.sh containers on cores 12-15 at nice 19 (its correctness default), -Xmx2g, cap 3g, database on
# the real filesystem (run1.sh's ~/hunt-work), on 26.11.1 (A) and the sweep's B, JDK 25 and 21. Small sizes.
set -u
H=$(cd "$(dirname "$0")" && pwd); K=$(dirname "$H"); R=$(dirname "$K"); RUN1=$R/regression-sweep-66e6cadca0-20261021/run1.sh
O=${1:-$H/out}; mkdir -p "$O"
LA=$HOME/build-scratch/tb-lib/0f3bb2238c/arcadedb-lib; LB=$HOME/build-scratch/tb-lib/1527488fb5/arcadedb-lib
export CORES=12-15 NICE=19 XMX=2g MEM=3g TMO=900
fails=0
run() { # run LABEL LIB JDK PROGRAM ARGS...
  local label=$1 lib=$2 jdk=$3 prog=$4; shift 4
  "$RUN1" "$prog" "$lib" "$jdk" "$O/$label-jdk$jdk" "$@" > /dev/null 2>&1
  if grep -q '^# exit 0' "$O/$label-jdk$jdk.txt" 2>/dev/null; then echo "ok   $label jdk$jdk"; else echo "FAIL $label jdk$jdk (see $O/$label-jdk$jdk.raw)"; fails=$((fails + 1)); fi
}
for J in 25 21; do
  for arm in A B; do
    if [ $arm = A ]; then L=$LA; else L=$LB; fi
    run rangeagg-$arm "$L" $J "$H/RangeAggWarmup.java" 200000 1000 all
    run lookup-sqlparam-$arm "$L" $J "$H/SqlPointLookupCold.java" 20000 3000 0
    run lookup-cypherparam-$arm "$L" $J "$H/SqlPointLookupCold.java" 20000 3000 2
  done
done
echo "failures: $fails"
[ "$fails" = 0 ]
