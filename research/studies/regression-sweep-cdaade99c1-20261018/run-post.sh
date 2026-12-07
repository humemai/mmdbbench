#!/usr/bin/env bash
# run-post.sh: follow-ups after run-full.sh, serial, one process. (1) jobs that hit OutOfMemoryError at the reduced 768m / 1536m heaps are re-run at normal size, (2) the VectorDiff.ef100 SEVER line seen only on N is re-run on both arms three times, (3) the A/B timing chain.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
rm -f "$S"/out/rid-lookup-scaling/RidLookupScaling.new-25.*
"$S/chain.sh" >> "$S/chain.log" 2>&1
rm -rf "$S/out/crash-hunt"; mkdir -p "$S/out/crash-hunt"
XMX=3g MEM=4g "$S/crash-hunt.sh" "new ref" > "$S/crash-hunt.log" 2>&1
mkdir -p "$S/out/rerun"
for r in 1 2 3; do for arm in base new; do
  L=$H/jars-cdaade99c1/arcadedb-lib; [ $arm = base ] && L=$H/jars-a77e4fef37/arcadedb-lib
  for J in 25; do
    JVMFLAGS="-Dtrace=true -Ddelpct=20 -Def=100" XMX=3g MEM=4g TMO=1800 NICE=19 "$S/run1.sh" "$S/../vector-diff/VectorDiff.java" "$L" $J "$S/out/rerun/VectorDiff.ef100.r$r.$arm-$J" 20000 100
  done
done; done
"$S/ab-chain-n.sh" > "$S/ab-chain-n.log" 2>&1
echo RUN-POST-DONE >> "$S/ab-chain-n.log"
