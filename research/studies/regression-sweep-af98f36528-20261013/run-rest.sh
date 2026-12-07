#!/usr/bin/env bash
# run-rest.sh: everything after run-all.sh, one background process, serial: redo skipped, list-e / list-f (both arms), the kill -9 harnesses, the wrong-answer differential (graph, LSQB, documents, time series).
# Cores 14-15 nice 19. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd)
"$S/redo_skipped.sh" > "$S/redo1.log" 2>&1; "$S/chain.sh" >> "$S/chain.log" 2>&1; "$S/chain-d.sh" >> "$S/chain-d.log" 2>&1
"$S/chain-f.sh" > "$S/chain-f.log" 2>&1
"$S/chain-e.sh" > "$S/chain-e.log" 2>&1
"$S/crash-hunt.sh" "new ref" > "$S/crash-hunt.log" 2>&1
"$S/wad/chain-wad.sh" > "$S/wad/chain-wad.log" 2>&1
"$S/wad/docs-ts/batch_docs.sh" > "$S/wad/docs-ts/logs/batch_docs.log" 2>&1
export GATE_WAIT=7200   # second pass: wait for memory
"$S/redo_skipped.sh" > "$S/redo2.log" 2>&1; "$S/chain.sh" >> "$S/chain.log" 2>&1; "$S/chain-d.sh" >> "$S/chain-d.log" 2>&1; "$S/chain-f.sh" >> "$S/chain-f.log" 2>&1; "$S/chain-e.sh" >> "$S/chain-e.log" 2>&1
echo RUN-REST-DONE >> "$S/chain-f.log"
