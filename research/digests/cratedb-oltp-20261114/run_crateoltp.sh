#!/usr/bin/env bash
# run_crateoltp.sh (2026-11-14): runs the stages of ORDER.txt one after the other, rep-major (rep 1 of both sizes is the canary), beside no other timed job.
# NEW file, installed by `cratedb_oltp.py install --apply` into ~/stages-2611c/crateoltp/. Needs ~/CRATEOLTP.go (a file only the owner writes).
# Waits (poll 30 s, cap CRATEOLTP_WAIT_MAX_S, default 6 h) until no runner.py and no running stage is alive; a stage in state T (SIGSTOP, the post3 hold) does not count.
# It refuses to start when a chain loop (seq_relaunch, run_post*) is alive and no stage is held: the loop would start a stage beside the cells.
# It stops at the first stage that ends without its `finished` line (a planned cell without a clean row aborts its stage), so a bad canary costs one cell.
set -u
D=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
S=${CRATEOLTP_STATUS:-$HOME/STATUS.txt}; GO=${CRATEOLTP_GO:-$HOME/CRATEOLTP.go}
say() { echo "[$(date -Is)] CRATEOLTP driver: $*" >> "$S"; }
[ -e "$GO" ] || { say "REFUSED: no $GO"; exit 2; }
exec 8> "$D/.driver.lock"; flock -n 8 || { say "REFUSED: another driver holds $D/.driver.lock"; exit 2; }
busy() {  # prints what is running beside us and returns 0 when something is
  ps -eo pid=,stat=,args= | awk '$2 !~ /^T/ && /[r]unner\.py/ {print "runner: " $0; f=1}
    $2 !~ /^T/ && $3 == "bash" && $4 ~ /(^|\/)q[A-Z]+[0-9]+\.sh$/ && $4 !~ /qOC/ {print "stage: " $0; f=1}
    END {exit f ? 0 : 1}'
}
loops=$(ps -eo args= | awk '/[s]eq_relaunch|[r]un_post/ {n++} END {print n+0}')
held=$(ps -eo stat=,args= | awk '$1 ~ /^T/ && $2 == "bash" && $3 ~ /(^|\/)q[A-Z]+[0-9]+\.sh$/ {n++} END {print n+0}')
if [ "$loops" -gt 0 ] && [ "$held" -eq 0 ] && [ "${CRATEOLTP_ALLOW_UNHELD:-0}" != 1 ]; then
  say "REFUSED: a chain loop is alive ($loops process(es)) and no stage is held: hold it first (post3_hold.sh hold --apply, see the runbook)"; exit 2
fi
say "start (chain loops $loops, held stages $held)"
while read -r id _rest; do
  [ -n "$id" ] || continue
  if grep -qxF "$id" "$D/done.list" 2> /dev/null; then say "$id is in done.list already, skipped"; continue; fi
  [ -e "$GO" ] || { say "STOP: $GO was removed before $id"; exit 3; }
  t0=$(date +%s)
  while out=$(busy); do
    [ $(( $(date +%s) - t0 )) -lt "${CRATEOLTP_WAIT_MAX_S:-21600}" ] || { say "STOP: still busy before $id after the wait cap: $(echo "$out" | head -2 | tr '\n' ' ')"; exit 4; }
    sleep 30
  done
  say "starting $id"
  bash "$D/$id.sh" >> "$D/$id.out" 2>&1; rc=$?
  if [ "$rc" -eq 0 ] && tail -n 600 "$S" | grep -qF "] $id finished"; then echo "$id" >> "$D/done.list"; say "$id done"
  else say "STOP: $id ended rc=$rc without a finished line; the driver stops and starts nothing more"; exit 5; fi
done < "$D/ORDER.txt"
say "finished: every stage of ORDER.txt ran"
