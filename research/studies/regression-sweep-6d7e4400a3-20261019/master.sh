#!/usr/bin/env bash
# master.sh: the rest of the sweep, in order, each stage waiting at the memory gate by itself (MemAvailable minus cap >= 8 GiB): list-h + upgrade check, the follow-up reruns, then the A/B timing chain.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd)
"$S/chain-h.sh" > "$S/chain-h.log" 2>&1
"$S/post.sh" > "$S/post.log" 2>&1
"$S/ab-chain-n.sh" > "$S/ab-chain-n.log" 2>&1
echo MASTER-DONE > "$S/master.done"
