#!/usr/bin/env bash
# REMOVE WHEN: the #10303 view question is answered. After the main diagnostic, GavViewDiag2 on the PR head and on main, 150 seeds per mode.
cd "$(dirname "$0")"; until grep -q DIAG-MAIN-DONE diag-main.log 2>/dev/null; do sleep 30; done
for S in 8350d92fec cdaade99c1; do for M in SYNCHRONOUS ASYNCHRONOUS; do ./diag2.sh $S $M 1 150; done; done; echo DIAG2-DONE
