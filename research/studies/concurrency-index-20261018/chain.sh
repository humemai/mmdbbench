#!/usr/bin/env bash
# REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
# chain.sh CPUS KIND... : main seeds 1-40 at 2 and 4 threads; then for WRONG configs a 1-thread control (same total commits) and a 26.10.2 re-run.
H=$(cd "$(dirname "$0")" && pwd); CPU=$1; shift; M=cdaade99c1; R=e5040d0339
for k in "$@"; do for t in 2 4; do "$H/run.sh" $M $CPU $k 1 40 $t 200; done; done
for k in "$@"; do for t in 2 4; do
  f="$H/out/$k-$M-${t}t.txt"
  if grep -aq "^DONE.* [1-9][0-9]* of 40 WRONG" "$f"; then
    "$H/run.sh" $M $CPU $k 1 40 1 $((200*t)); mv "$H/out/$k-$M-1t.txt" "$H/out/$k-$M-control-from${t}t.txt"
    "$H/run.sh" $R $CPU $k 1 40 $t 200
  fi
done; done
echo CHAIN-DONE > "$H/out/chain-$CPU.done"
