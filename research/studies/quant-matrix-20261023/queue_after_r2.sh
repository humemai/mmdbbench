#!/usr/bin/env bash
# REMOVE WHEN: the quant-matrix rerun ran (out/quant-matrix-20261024/DONE) or was cancelled. queue_after_r2.sh: a waiting process (sleep loop, no CPU) that starts the quant-matrix rerun (fallback_stage.sh quant-matrix-r2) right after native-scale ends.
# It counts the `] native-scale END rc=` lines already in STATUS.txt when armed (the cancelled run's rc=130 line is one; the pattern must not occur in its own STATUS text, the first arming matched itself on 2026-10-24 and went straight to fallback_stage.sh, which is harmless because fallback_stage.sh waits for lanes/fallback.lock, held by native-scale's queue_alone.sh until it ends) and starts when a new one appears; fallback_stage.sh then takes lanes/fallback.lock and checks the turbo gate. Start from BASH: setsid nohup bash ~/ab-2610/repros/quant-matrix-20261023/queue_after_r2.sh > /dev/null 2>&1 < /dev/null &
# Cancel: touch ~/ab-2610/conf/skip-quant-matrix-r2, or kill this process.
set -u
AB=$HOME/ab-2610; S=$HOME/STATUS.txt; . "$AB/lib/stage_lib.sh"
n0=$(grep -c '\] native-scale END rc=' "$S" 2>/dev/null); n0=${n0:-0}
say "quant-matrix-r2: queue_after_r2 armed (PID $$): starts after the next native-scale end line in STATUS (now $n0 old ones); cancel: conf/skip-quant-matrix-r2"
until [ "$(grep -c '\] native-scale END rc=' "$S" 2>/dev/null)" -gt "$n0" ]; do [ -e "$AB/conf/skip-quant-matrix-r2" ] && { say "quant-matrix-r2: queue_after_r2 stopped (skip file)"; exit 0; }; sleep 120; done
say "quant-matrix-r2: native-scale ended: starting fallback_stage.sh quant-matrix-r2"
exec bash "$AB/lanes/fallback_stage.sh" quant-matrix-r2
