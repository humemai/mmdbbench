#!/usr/bin/env bash
# crateoltp_after_post3.sh (2026-11-14, NEW file): starts the CrateDB OLTP driver after the post3 driver has FINISHED (its STATUS line), never in a gap between two post3 stages.
# The comparator chain is dropped (DECISIONS #335), so there is no chain to hold. Needs ~/CRATEOLTP.go (the owner's go), the installed ~/stages-2611c/crateoltp/run_crateoltp.sh.
# Start: cd ~/stages-2611c/crateoltp && setsid nohup bash crateoltp_after_post3.sh > after_post3.out 2>&1 < /dev/null & echo $! > after_post3.pid
# Cancel: touch ~/stages-2611c/crateoltp/AFTER.cancel (the waiter exits and starts nothing).
set -u
S=${CRATEOLTP_STATUS:-$HOME/STATUS.txt}; C=${CRATEOLTP_DIR:-$HOME/stages-2611c/crateoltp}; GO=${CRATEOLTP_GO:-$HOME/CRATEOLTP.go}
say() { echo "[$(date -Is)] CRATEOLTP WAITER $*" >> "$S"; }
exec 7> "$C/.after.lock"; flock -n 7 || { say "REFUSED: another waiter holds $C/.after.lock"; exit 2; }
[ -e "$GO" ] && [ -f "$C/run_crateoltp.sh" ] || { say "REFUSED: needs $GO and $C/run_crateoltp.sh"; exit 2; }
rm -f "$C/AFTER.cancel"
off=$(wc -l < "$S"); end=$(( $(date +%s) + ${CRATEOLTP_WAIT_MAX_S:-28800} ))
say "armed: waits for the line 'POST3 driver finished' and for no stage or runner process; then $C/run_crateoltp.sh; wait limit ${CRATEOLTP_WAIT_MAX_S:-28800} s"
while :; do
  [ ! -e "$C/AFTER.cancel" ] || { say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED: post3 did not finish in time; nothing started"; exit 3; }
  if tail -n +"$((off + 1))" "$S" | grep -q "POST3 driver finished: every stage of ORDER.txt ran" && ! ps -eo args= | grep -Eq "^bash (~/stages-2611c/[a-z0-9]+/native/)?q[A-Z]+[0-9]+\.sh|[r]unner\.py"; then break; fi
  sleep 30
done
say "post3 finished and no stage is alive: starting the CrateDB OLTP driver"
cd "$C" && exec bash run_crateoltp.sh 7>&- >> driver.out 2>&1 < /dev/null
