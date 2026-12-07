#!/usr/bin/env bash
# master4.sh: TsFresh9721 (default configuration) on N, the A/B timing chain at 2g in 3g, then the kill -9 harnesses (N only, one cycle per configuration; O = the previous sweep's outputs).
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
XMX=1280m MEM=2g TMO=3000 "$S/run1.sh" "$S/src/TsFresh9721.java" "$H/jars-af98f36528/arcadedb-lib" 25 "$S/out/rerun/TsFresh9721.new-25"
echo "$(date +%T) TsFresh9721 main new rc=$?"
"$S/ab-chain-n.sh" > "$S/ab-chain-n.log" 2>&1
mkdir -p "$S/out/crash-hunt"
XMX=2g MEM=3g "$S/crash-hunt1.sh" "new" > "$S/crash-hunt.log" 2>&1
"$S/cleanup_sweep.sh"
echo MASTER-DONE > "$S/master.done"
