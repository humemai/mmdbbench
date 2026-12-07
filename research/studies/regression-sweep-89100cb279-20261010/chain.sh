#!/usr/bin/env bash
# Regression sweep 2026-10-10: main 89100cb279 (arm 'new', CI jars in ~/build-scratch/jars-89100cb279/arcadedb-lib) against main fd407f1bc0 (arm 'base').
# Base outputs are NOT re-run: they are the 2026-10-09 sweep's arm 'new' (same scripts, same JDK images), read in place by compare_sweep.py.
# Only the new arm runs here. JDK 25 (+compact headers) and 21. Containers on cores 6-7 (run1.sh and the runners); run this script under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/ci-37842207157/arcadedb-lib [new]=$H/jars-89100cb279/arcadedb-lib)
declare -A IMG=([base]=arcadedb-snap:sweep-fd407f1bc0-ci [new]=arcadedb-snap:sweep-89100cb279-ci)
for J in 25 21; do for ARM in new; do
  L=${LIB[$ARM]}
  for l in list-c1 list-c2 list-c3 list-b; do "$S/queue.sh" "$S/$l.txt" "$L" $ARM $J; done
  o=$S/out/halloween/HalloweenSmall.b.$ARM-$J
  [ -s "$o.txt" ] || { TMO=1800 JVMFLAGS='-Dstmt=UPDATE~V~SET~a~=~a~+~%2$d,~b~=~b~+~1~WHERE~a~<~%1$d' "$S/run1.sh" "$S/../halloween/HalloweenSmall.java" "$L" $J "$o" 2000 1001 10; echo "$(date +%T) halloween b $ARM $J rc=$?"; }
  "$S/queue.sh" "$S/list-a.txt" "$L" $ARM $J
  "$S/cmds-a.sh" "${IMG[$ARM]}" $ARM $J
  echo "$(date +%T) JDK $J $ARM lists done"
done; done
"$S/cmds-heavy.sh" "${IMG[new]}" "${LIB[new]}" new 25 21
# probes (base outputs copied into out-extra)
for J in 25 21; do arm=new; L=${LIB[$arm]}
  [ -s "$S/out-extra/AggMatrix.$arm-$J.txt" ] || { MEM=3g XMX=2g TMO=900 TZUTC=1 "$S/run1.sh" "$S/src/AggMatrix.java" "$L" $J "$S/out-extra/AggMatrix.$arm-$J"; echo "$(date +%T) AggMatrix $arm $J rc=$?"; }
  for mode in plain reopen tx; do fl=""; [ $mode != plain ] && fl="-Dmode=$mode"
    [ -s "$S/out-extra/NullEqMatrix.$mode.$arm-$J.txt" ] || { JVMFLAGS="$fl" MEM=3g XMX=2g TMO=900 TZUTC=1 "$S/run1.sh" "$S/src/NullEqMatrix.java" "$L" $J "$S/out-extra/NullEqMatrix.$mode.$arm-$J"; echo "$(date +%T) NullEqMatrix $mode $arm $J rc=$?"; }
  done
  [ -s "$S/out-extra/GraphBatchDiff.$arm-$J.txt" ] || { NODB=1 MEM=3g XMX=2g TMO=900 "$S/run1.sh" "$S/src/GraphBatchDiff.java" "$L" $J "$S/out-extra/GraphBatchDiff.$arm-$J" /w/disk; echo "$(date +%T) GraphBatchDiff $arm $J rc=$?"; }
done
"$S/cleanup_sweep.sh"
echo CHAIN-DONE
