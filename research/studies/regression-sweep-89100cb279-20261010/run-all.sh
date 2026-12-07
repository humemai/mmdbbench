#!/usr/bin/env bash
# run-all.sh: the whole stdout/answer pass (new arm of the old list, then the 2026-10-10 additions on both arms). The quiet flag is set for the duration.
S=$(cd "$(dirname "$0")" && pwd)
touch "$HOME/build-scratch/.laptop-quiet"
"$S/chain.sh" > "$S/chain.log" 2>&1
"$S/chain-d.sh" > "$S/chain-d.log" 2>&1
echo RUN-ALL-DONE >> "$S/chain-d.log"
