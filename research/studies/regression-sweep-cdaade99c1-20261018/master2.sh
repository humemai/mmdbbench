#!/usr/bin/env bash
# master2.sh: the rest of the sweep after master.sh was stopped (the 4 GiB caps could not pass the memory gate): the follow-up reruns, then the A/B timing chain at 2g in 3g.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd)
"$S/post2.sh" > "$S/post2.log" 2>&1
"$S/ab-chain-n.sh" > "$S/ab-chain-n.log" 2>&1
echo MASTER-DONE > "$S/master.done"
