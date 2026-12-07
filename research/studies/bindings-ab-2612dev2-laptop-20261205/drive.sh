#!/usr/bin/env bash
# drive.sh: the loop of run_ab.sh, under its `timeout`: tier by tier (1 2 3 5), each tier on the native package and then on the JVM package; plan.sh run does the pairs (pair_ab.sh) and is resumable.
# Exit: 0 every pair done, 75 the deadline came first, anything else is plan.sh's own failure code (4 = three runs in a row without a RESULT line, or a package tree the runner refuses).
set -u
H=$(cd "$(dirname "$0")" && pwd)
for t in ${TIERS:-1 2 3 5}; do
  for p in ${PACKAGES:-native jvm}; do
    echo "$(date +%T) tier $t package $p start"
    PACKAGE=$p "$H/plan.sh" run "$t"; rc=$?
    [ "$rc" = 75 ] && { echo "$(date +%T) tier $t $p paused at the deadline"; exit 75; }
    [ "$rc" = 0 ] || { echo "$(date +%T) tier $t $p rc=$rc: stop"; exit "$rc"; }
  done
done
echo ALLDONE
