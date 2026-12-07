#!/usr/bin/env bash
# after_crateoltp.sh (2026-11-14, NEW; REMOVE WHEN: the post4 candidates are built). ON THE MINI: waits for the line 'CRATEOLTP driver: finished' in ~/STATUS.txt (after the offset at arming) and for
# no stage, runner or driver process, then runs the candidate kit: fetch, check --net, queue (class bulk; the kit's own guard still refuses beside a solo cell or a compare lane).
# The owner approved the downloads on 2026-11-14 ('is fine'). Dead-man: CAND_UNTIL is 13 h after the start of the fetch. Cancel: touch ~/cand-builds/AFTER.cancel.
set -u
S=${CAND_STATUS:-$HOME/STATUS.txt}; K=$HOME/cand-builds/kit; C=$HOME/cand-builds
say() { echo "[$(date -Is)] CAND WAITER $*" >> "$S"; }
mkdir -p "$C"; exec 7> "$C/.after.lock"; flock -n 7 || { say "REFUSED: another waiter holds the lock"; exit 2; }
[ -x "$K/cand.sh" ] && [ -f "$K/queue-post4.txt" ] || { say "REFUSED: the kit is not deployed in $K"; exit 2; }
rm -f "$C/AFTER.cancel"
off=$(wc -l < "$S"); end=$(( $(date +%s) + 43200 ))
say "armed: waits for 'CRATEOLTP driver: finished' and no stage or runner; then fetch, check --net, queue; wait limit 12 h"
while :; do
  [ ! -e "$C/AFTER.cancel" ] || { say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED: the CrateDB driver did not finish in time; nothing started"; exit 3; }
  if tail -n +"$((off + 1))" "$S" | grep -qF "CRATEOLTP driver: finished" && ! ps -eo args= | grep -Eq "^bash (~/stages-2611c/[a-z0-9]+/native/)?q[A-Z]+[0-9]+\.sh|[r]unner\.py|[r]un_crateoltp|[r]un_post3"; then break; fi
  sleep 60
done
export CAND_UNTIL=$(date -d '+13 hours' '+%F %H:%M')
say "the CrateDB OLTP rerun is finished and nothing runs: starting the candidate kit (CAND_UNTIL $CAND_UNTIL)"
bash "$K/cand.sh" fetch >> "$C/after.out" 2>&1 || { say "STOP: fetch failed or was refused (see $C/after.out); nothing built"; exit 4; }
bash "$K/cand.sh" check --net >> "$C/after.out" 2>&1 || { say "STOP: check --net failed (see $C/after.out)"; exit 5; }
bash "$K/cand.sh" queue "$K/queue-post4.txt" >> "$C/after.out" 2>&1; rc=$?
say "the candidate queue ended rc=$rc; the table is in $C/queue/<id>/SUMMARY.md"
