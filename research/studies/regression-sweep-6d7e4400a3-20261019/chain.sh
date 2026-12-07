#!/usr/bin/env bash
# Regression sweep 2026-10-11: main 6d7e4400a3 (arm 'new' = N, jars ~/build-scratch/jars-6d7e4400a3/arcadedb-lib) against main a77e4fef37 (arm 'base' = O).
# Base outputs are NOT re-run: they are the 2026-10-10 sweep's arm 'new' (a77e4fef37) (same scripts, same JDK images), read in place by compare_sweep.py.
# Only the new arm runs here. JDK 25 (+compact headers) and 21. Correctness pass: containers on cores 14-15 at nice 19 (run1.sh and the runners); run this script under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-a77e4fef37/arcadedb-lib [new]=$H/jars-6d7e4400a3/arcadedb-lib)
declare -A IMG=([base]=arcadedb-snap:sweep-a77e4fef37-ci [new]=arcadedb-snap:sweep-6d7e4400a3-ci)
for J in 25 21; do for ARM in new; do
  L=${LIB[$ARM]}
  for l in list-c1 list-c2 list-c3 list-b; do "$S/queue.sh" "$S/$l.txt" "$L" $ARM $J; done
  o=$S/out/halloween/HalloweenSmall.b.$ARM-$J
  [ -s "$o.txt" ] || { TMO=1800 JVMFLAGS='-Dstmt=UPDATE~V~SET~a~=~a~+~%2$d,~b~=~b~+~1~WHERE~a~<~%1$d' "$S/run1.sh" "$S/../halloween/HalloweenSmall.java" "$L" $J "$o" 2000 1001 10; echo "$(date +%T) halloween b $ARM $J rc=$?"; }
  "$S/queue.sh" "$S/list-a.txt" "$L" $ARM $J
  [ -z "${SKIP_BIG:-}" ] && "$S/cmds-a.sh" "${IMG[$ARM]}" $ARM $J
  echo "$(date +%T) JDK $J $ARM lists done"
done; done
[ -z "${SKIP_BIG:-}" ] && "$S/cmds-heavy.sh" "${IMG[new]}" "${LIB[new]}" new 25 21
# probes (base outputs copied into out-extra)
[ -z "${SKIP_BIG:-}" ] && for J in 25 21; do arm=new; L=${LIB[$arm]}
  [ -s "$S/out-extra/AggMatrix.$arm-$J.txt" ] || { MEM=3g XMX=2g TMO=900 TZUTC=1 "$S/run1.sh" "$S/src/AggMatrix.java" "$L" $J "$S/out-extra/AggMatrix.$arm-$J"; echo "$(date +%T) AggMatrix $arm $J rc=$?"; }
  for mode in plain reopen tx; do fl=""; [ $mode != plain ] && fl="-Dmode=$mode"
    [ -s "$S/out-extra/NullEqMatrix.$mode.$arm-$J.txt" ] || { JVMFLAGS="$fl" MEM=3g XMX=2g TMO=900 TZUTC=1 "$S/run1.sh" "$S/src/NullEqMatrix.java" "$L" $J "$S/out-extra/NullEqMatrix.$mode.$arm-$J"; echo "$(date +%T) NullEqMatrix $mode $arm $J rc=$?"; }
  done
  [ -s "$S/out-extra/GraphBatchDiff.$arm-$J.txt" ] || { NODB=1 MEM=3g XMX=2g TMO=900 "$S/run1.sh" "$S/src/GraphBatchDiff.java" "$L" $J "$S/out-extra/GraphBatchDiff.$arm-$J" /w/disk; echo "$(date +%T) GraphBatchDiff $arm $J rc=$?"; }
done
"$S/cleanup_sweep.sh"
echo CHAIN-DONE
