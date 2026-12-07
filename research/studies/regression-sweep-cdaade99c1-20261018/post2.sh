#!/usr/bin/env bash
# post2.sh (post.sh minus the finished VectorMissing runs, plus TsFresh main on N at 2 GiB): follow-ups after run-full.sh, serial, one process, cores 14-15 nice 19. (1) VectorMissingAfterConcurrentLoad.compact on JDK 21 (N timed out at the 300 s limit in the main pass; 3 runs per arm at the same settings, then at 2 GiB),
# (2) RidLookupScaling JDK 21 at 2 GiB (OOM at 768m), (3) VectorDiff.ef100 3 runs per arm (SEVER line seen once on N in the main pass), (4) the runs the main pass lost to the container memory cap (exit 137):
# IndexVsScanDiff JDK 21, GroupedNeighborsChurn u2 O JDK 21, (5) CrashLifecycle round 4 (memory gate), (6) the kill -9 harnesses (GavCrash, TsCrash) on both builds.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch; R=$S/..
declare -A LIB=([base]=$H/jars-a77e4fef37/arcadedb-lib [new]=$H/jars-cdaade99c1/arcadedb-lib)
mkdir -p "$S/out/rerun"
for arm in new; do for J in 21 25; do
  [ -s "$S/out/rerun/VectorMissing.compact.big.$arm-$J.txt" ] && continue
  TZUTC=1 TMO=600 XMX=2g MEM=3g "$S/run1.sh" "$R/hunt-crash-20261003/VectorMissingAfterConcurrentLoad.java" "${LIB[$arm]}" $J "$S/out/rerun/VectorMissing.compact.big.$arm-$J" compact 30
  echo "$(date +%T) VectorMissing big $arm $J rc=$?"
done; done
for arm in base new; do
  TMO=1800 XMX=2g MEM=3g "$S/run1.sh" "$R/rid-lookup-scaling/RidLookupScaling.java" "${LIB[$arm]}" 21 "$S/out/rerun/RidLookupScaling.big.$arm-21" 300000 10
  echo "$(date +%T) RidLookupScaling $arm 21 rc=$?"
done
for r in 1 2 3; do for arm in base new; do
  JVMFLAGS="-Dtrace=true -Ddelpct=20 -Def=100" XMX=2g MEM=3g TMO=1800 "$S/run1.sh" "$R/vector-diff/VectorDiff.java" "${LIB[$arm]}" 25 "$S/out/rerun/VectorDiff.ef100.r$r.$arm-25" 20000 100
  echo "$(date +%T) VectorDiff r$r $arm rc=$?"
done; done
for arm in base new; do for r in 3 4 5; do
  XMX=2g MEM=3g TMO=900 "$S/run1.sh" "$S/src/IndexVsScanDiff.java" "${LIB[$arm]}" 21 "$S/out/rerun/IndexVsScanDiff.r$r.$arm-21" 15
  echo "$(date +%T) IndexVsScanDiff r$r $arm 21 rc=$?"
done; done
XMX=1g MEM=2g TMO=900 JVMFLAGS=-Dhotdel=0 "$S/run1.sh" "$S/src/GroupedNeighborsChurn.java" "${LIB[base]}" 21 "$S/out/rerun/GroupedNeighborsChurn.u2.base-21" 40
echo "$(date +%T) GroupedNeighborsChurn u2 base 21 rc=$?"
XMX=1280m MEM=2g TMO=3000 "$S/run1.sh" "$S/../fresh-code-diff-20261010/src/TsFresh.java" "${LIB[new]}" 25 "$S/out/rerun/TsFresh.new-25"; echo "$(date +%T) TsFresh main new rc=$?"
"$S/crash.sh" 4 25
rm -rf "$S/out/crash-hunt"; mkdir -p "$S/out/crash-hunt"
XMX=2g MEM=3g "$S/crash-hunt.sh" "new ref" > "$S/crash-hunt.log" 2>&1
"$S/cleanup_sweep.sh"
echo POST-DONE > "$S/post.done"
