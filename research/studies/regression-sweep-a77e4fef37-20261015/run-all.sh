#!/usr/bin/env bash
# run-all.sh: the whole correctness pass on build N (a77e4fef37); one background process, serial, cores 14-15 nice 19. Run: nohup nice -n 19 taskset -c 10-11 ./run-all.sh
S=$(cd "$(dirname "$0")" && pwd)
"$S/chain.sh" >> "$S/chain.log" 2>&1
"$S/chain-d.sh" >> "$S/chain-d.log" 2>&1
echo RUN-ALL-DONE >> "$S/chain-d.log"
