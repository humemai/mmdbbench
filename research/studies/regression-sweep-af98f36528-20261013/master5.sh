#!/usr/bin/env bash
# master5.sh: the A/B timing chain at 2g in 3g (N = 12 kept rounds), then the kill -9 harnesses (N only, one cycle per configuration; O = the previous sweep's outputs).
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd)
"$S/ab-chain-n.sh" > "$S/ab-chain-n.log" 2>&1
mkdir -p "$S/out/crash-hunt"
XMX=2g MEM=3g "$S/crash-hunt1.sh" "new" > "$S/crash-hunt.log" 2>&1
"$S/cleanup_sweep.sh"
echo MASTER-DONE > "$S/master.done"
