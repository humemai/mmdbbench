#!/usr/bin/env bash
# run-full.sh: the whole correctness pass in two phases. Cores 14-15 nice 19, one container at a time, 2 h wait at the memory gate.
# 2026-10-11: the laptop sits at MemAvailable 9 to 10.7 GB (desktop + another AI session), below the 8 GiB + cap threshold for a 2 GiB cap and far below it for a 4 GiB cap.
# Repros without their own XMX/MEM in the list line run with -Xmx768m in a 1 GiB cap (gate: MemAvailable - 1 GiB >= 8 GiB); a diff that could come from the smaller heap is re-run at 2 GiB.
# Phase 1 (SKIP_BIG=1): every job whose cap is 2 GiB or less. Phase 2: the jobs with caps of 3 GiB and more (they wait at the gate), then the wrong-answer differential.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd)
export XMX=768m MEM=1g
SKIP_BIG=1 "$S/run-all.sh"
"$S/chain-f.sh" > "$S/chain-f.log" 2>&1
"$S/chain-e.sh" > "$S/chain-e.log" 2>&1
SKIP_BIG=1 "$S/crash-hunt.sh" "new ref" > "$S/crash-hunt.log" 2>&1
echo PHASE1-DONE > "$S/phase1.done"
unset XMX MEM
"$S/redo_skipped.sh" > "$S/redo.log" 2>&1
"$S/run-all.sh"
"$S/wad/chain-wad.sh" > "$S/wad/chain-wad.log" 2>&1
"$S/wad/docs-ts/batch_docs.sh" > "$S/wad/docs-ts/logs/batch_docs.log" 2>&1
echo RUN-FULL-DONE > "$S/run-full.done"
