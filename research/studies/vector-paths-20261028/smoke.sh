#!/usr/bin/env bash
# REMOVE WHEN: the vector-paths-20261028 study is reported or dropped. smoke.sh: the MEASURE-queue smoke (cores 4,5, JDK 25 in docker, UNTIMED, minutes): compile PathsBench.java, prep a tiny database (10,000 rows of the SIFT prep, 50 queries,
# its own directory ~/build-scratch/vector-paths-20261028-smoke, never the real $PREP), then ONE short pass (50 queries, warm-up at most 20 queries or 2 s) of every shape of every unit (22 runs: the 17 shapes and the 5 A/A arms java-api-z / java-allow-z, one fresh JVM each) through run_one.sh.
# Prints one RESULT line per shape (and the INFO lines of the first run of each unit: index metadata, efSearch each shape ran with). Exit 0 only when all 22 shapes printed CHECK ok; any other outcome (compile error, prep failure,
# an empty run, a missing shape) exits nonzero. Nothing here is a timing: the p50 values of this pass mean nothing.
set -u
H=$(cd "$(dirname "$0")" && pwd); SB=$HOME/build-scratch/vector-paths-20261028-smoke
[ "$SB" = "$HOME/build-scratch/vector-paths-20261028-smoke" ] && [ -n "$HOME" ] && rm -rf "${SB:?}" && mkdir -p "$SB/logs" || { echo "smoke.sh: cannot prepare $SB" >&2; exit 1; }
export BASE=$SB PREP=$SB/prep CLS=$SB/classes NQ=50 WARM=20 WARMS=2 CPUS=4,5; unset FORCE_PREP
. "$H/env.sh"
PREP_CPUS=4,5 bash "$H/prep.sh" 10000 50 > "$SB/logs/prep.log" 2>&1; rc=$?; cat "$SB/logs/prep.log"
[ $rc = 0 ] || { echo "SMOKE FAIL: prep.sh rc $rc"; exit 1; }
want=0; ok=0
for u in $UNITS; do
  first=1
  for s in $(shapes_all_of "$u"); do
    want=$((want + 1)); NAME=vpaths-smoke-$u-$s bash "$H/run_one.sh" "$u" "$s" > "$SB/logs/$u.$s.txt" 2>&1; rc=$?
    if grep -a -q "^CHECK ok $u.$s\$" "$SB/logs/$u.$s.txt" && [ $rc = 0 ]; then ok=$((ok + 1)); else echo "SMOKE FAIL $u $s rc $rc:"; head -c 3000 "$SB/logs/$u.$s.txt"; fi
    [ $first = 1 ] && { grep -a "^INFO" "$SB/logs/$u.$s.txt" | cut -c1-500; first=0; }
    grep -a "^RESULT" "$SB/logs/$u.$s.txt" || echo "RESULT none unit $u shape $s"
  done
done
echo "SMOKE $ok/$want shapes CHECK ok"
[ "$want" = 22 ] && [ "$ok" = "$want" ] && echo "SMOKE ok" || { echo "SMOKE FAIL"; exit 1; }
