#!/usr/bin/env bash
# REMOVE WHEN: the quant-matrix study ran (out/quant-matrix-20261023/DONE) or was cancelled. queue_after.sh: a waiting process (sleep loop, no CPU) that starts the quant-matrix fallback stage right after the pq-out stage of the fallback chain
# ended: fallback_chain.sh is already running (its for-loop is fixed, bash must not be edited in place), so this is a second link, not an edit. Start from BASH: setsid nohup bash ~/ab-2610/repros/quant-matrix-20261023/queue_after.sh > /dev/null 2>&1 < /dev/null &
# Waits for the STATUS line of fb-pq-out ("driver exited" or "not run"), then exec fallback_stage.sh quant-matrix (which itself waits for qMA06 and takes the fallback lock). Cancel: touch ~/ab-2610/conf/skip-quant-matrix, or kill this process.
set -u
AB=$HOME/ab-2610; S=$HOME/STATUS.txt; . "$AB/lib/stage_lib.sh"
say "quant-matrix: queue_after armed (PID $$): starts after the fallback stage pq-out ends ('fb-pq-out: ... driver exited|not run'); cancel: conf/skip-quant-matrix"
until grep -q -E 'fb-pq-out: (pq-out driver exited|not run)' "$S" 2>/dev/null; do [ -e "$AB/conf/skip-quant-matrix" ] && { say "quant-matrix: queue_after stopped (skip file)"; exit 0; }; sleep 120; done
say "quant-matrix: pq-out stage ended: starting fallback_stage.sh quant-matrix"
exec bash "$AB/lanes/fallback_stage.sh" quant-matrix
