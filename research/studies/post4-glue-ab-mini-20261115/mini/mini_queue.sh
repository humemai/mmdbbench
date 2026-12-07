#!/usr/bin/env bash
# mini_queue.sh "PR PR ..." (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). ON THE MINI, started by hand or a waiter: runs mini_run.sh for each candidate PR in the order given, one study at a time (the solo lane; the study's own
# timed lock and the lane kit's lease keep a second one out). Per candidate: MINI_PER_CAND_HOURS (default 6) of dead-man deadline; exit 75 of mini_run.sh (paused at the deadline) is resumed up to twice (finished runs are skipped), any other
# non-zero code stops the queue and says so in ~/STATUS.txt (4 = a refusal, 1 = the study stopped). It stops before the next candidate when ~/studies/post4-glue-ab-20261115/QUEUE-STOP exists.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/mini_env.sh" || exit 1
STATUS=${MINI_STATUS:-$HOME/STATUS.txt}
say() { echo "[$(date -Is)] STUDY QUEUE (post4) $*" >> "$STATUS"; }
LIST=${1:?usage: mini_queue.sh "390 391 ..."}
PER=${MINI_PER_CAND_HOURS:-6}
say "start: candidates $LIST, $PER h of dead-man each"
for pr in $LIST; do
  [ ! -e "$MINI_ROOT/QUEUE-STOP" ] || { say "QUEUE-STOP exists: nothing more starts (next was $pr)"; exit 0; }
  tries=0
  while :; do
    until=$(date -d "+$PER hours" '+%F %H:%M')
    MINI_UNTIL="$until" bash "$H/mini_run.sh" "$pr" > "$MINI_ROOT/queue-$pr.out" 2>&1; rc=$?
    say "candidate $pr: mini_run.sh rc=$rc ($(tail -n 1 "$MINI_ROOT/queue-$pr.out" | cut -c1-200))"
    [ "$rc" = 0 ] && break
    if [ "$rc" = 75 ] && [ "$tries" -lt 2 ]; then tries=$((tries + 1)); continue; fi
    say "stop: candidate $pr ended with rc=$rc; the queue does not go on"
    exit "$rc"
  done
done
say "queue done: $LIST"
