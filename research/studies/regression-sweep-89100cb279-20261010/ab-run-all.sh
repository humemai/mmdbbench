#!/usr/bin/env bash
# ab-run-all.sh: wait for run-all.sh, then the A/B chain; the quiet flag is removed at the end.
S=$(cd "$(dirname "$0")" && pwd)
trap 'rm -f "$HOME/build-scratch/.laptop-quiet"' EXIT
until grep -q RUN-ALL-DONE "$S/chain-d.log" 2>/dev/null; do sleep 20; done
touch "$HOME/build-scratch/.laptop-quiet"
"$S/ab-chain-d.sh" > "$S/ab-chain-d.log" 2>&1
