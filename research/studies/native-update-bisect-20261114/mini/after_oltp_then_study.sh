#!/usr/bin/env bash
# after_oltp_then_study.sh (2026-11-14, NEW; REMOVE WHEN: the native-update-bisect study is finished). ON THE MINI. Pattern of ~/cand-builds/kit/after_crateoltp.sh, which it REPLACES for this one night:
# waits until the last CrateDB OLTP stage (qOC32) is in ~/stages-2611c/crateoltp/done.list and no stage, runner or driver is alive; then until the lane kit's guard prints 'guard: clean'; then mini_dry.sh, then (only if the dry run passed) mini_run.sh
# with a dead-man deadline of 8 h; then it does what after_crateoltp.sh does (cand.sh fetch, check --net, queue; CAND_UNTIL 13 h), so the candidate builds follow the study and never run beside it.
# WHY IT REPLACES THE CANDIDATE WAITER (read 2026-11-14, read-only): (1) both would fire on the same event; (2) the guard counts after_crateoltp.sh itself as a 'cratedb OLTP driver' (its name matches), so the guard of this study would never print clean while that
# waiter lives; (3) ~/cand-builds/kit/lanes.py has no solo-lease check, so the study's lease would not hold the candidate kit back. So: cancel that waiter first (touch ~/cand-builds/AFTER.cancel; it exits within 60 s), then arm this one.
# It takes the same lock ~/cand-builds/.after.lock, so the two waiters can never both be armed. If a step of the candidate kit changes, diff after_crateoltp.sh against the last block of this file before arming.
# Start: cd ~/studies/native-update-bisect-20261114 && setsid nohup bash repros/native-update-bisect-20261114/mini/after_oltp_then_study.sh > waiter.start.out 2>&1 < /dev/null & echo $! > waiter.pid
# Cancel: touch ~/studies/native-update-bisect-20261114/AFTER.cancel (nothing starts; the candidate waiter is NOT re-armed: do that by hand). Wait limit MINI_WAIT_MAX_S (default 43200 s = 12 h), then EXPIRED and nothing starts.
set -u
S=${MINI_STATUS:-$HOME/STATUS.txt}; D=${MINI_OLTP_DIR:-$HOME/stages-2611c/crateoltp}; LAST=${MINI_OLTP_LAST:-qOC32}
R=$HOME/studies/native-update-bisect-20261114; M=$R/repros/native-update-bisect-20261114/mini; K=$HOME/cand-builds/kit; C=$HOME/cand-builds
say() { echo "[$(date -Is)] STUDY WAITER $*" >> "$S"; }
mkdir -p "$C" "$R" || exit 2
exec 7> "$C/.after.lock"; flock -n 7 || { say "REFUSED: another waiter holds $C/.after.lock (the candidate waiter after_crateoltp.sh: touch $C/AFTER.cancel and wait 60 s)"; exit 2; }
[ -x "$M/mini_run.sh" ] && [ -x "$M/mini_dry.sh" ] && [ -f "$R/.deployed" ] || { say "REFUSED: the study is not deployed in $R (mini_deploy.sh on the laptop)"; exit 2; }
[ -x "$K/cand.sh" ] && [ -f "$K/queue-post4.txt" ] || { say "REFUSED: the candidate kit is not deployed in $K"; exit 2; }
rm -f "$R/AFTER.cancel"
end=$(( $(date +%s) + ${MINI_WAIT_MAX_S:-43200} ))
busy() { ps -eo args= | grep -Eq "^bash (~/stages-2611c/[a-z0-9]+/(native/)?)?q[A-Z]+[0-9]+\.sh|[r]unner\.py|[r]un_crateoltp|[r]un_post3"; }
say "armed: waits for $LAST in $D/done.list and no stage or runner, then the guard clean, then mini_dry.sh, mini_run.sh (8 h), then the candidate kit; wait limit ${MINI_WAIT_MAX_S:-43200} s; cancel: touch $R/AFTER.cancel"
while :; do
  [ ! -e "$R/AFTER.cancel" ] || { say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED: $LAST did not appear in done.list in time; nothing started"; exit 3; }
  if grep -qxF "$LAST" "$D/done.list" 2> /dev/null && ! busy; then break; fi
  sleep 60
done
say "$LAST is in done.list and nothing runs: waiting for the guard to print clean"
lastsay=0
while :; do
  [ ! -e "$R/AFTER.cancel" ] || { say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED: the guard did not print clean in time; the study did not run (the candidate kit was NOT started either: re-arm it by hand)"; exit 3; }
  g=$(python3 -I "$R/kit/lanes.py" guard 2>&1) && printf '%s\n' "$g" | grep -qx 'guard: clean' && break
  now=$(date +%s)
  if [ $((now - lastsay)) -ge 7200 ]; then say "the guard refuses, the study waits and nothing starts: $(printf '%s\n' "$g" | grep '^REFUSED' | head -n 3 | cut -c1-200 | tr '\n' '|')"; lastsay=$now; fi
  sleep 60
done
export MINI_UNTIL=${MINI_UNTIL:-$(date -d '+8 hours' '+%F %H:%M')}
say "the guard is clean: mini_dry.sh (study run until $MINI_UNTIL if it passes)"
bash "$M/mini_dry.sh" >> "$R/waiter.out" 2>&1; drc=$?
if [ "$drc" -eq 0 ]; then
  say "mini_dry.sh passed: mini_run.sh until $MINI_UNTIL"
  bash "$M/mini_run.sh" >> "$R/waiter.out" 2>&1; rrc=$?
  say "mini_run.sh ended rc=$rrc; $(grep -a '^VERDICT:' "$R/waiter.out" | tail -n 1 | cut -c1-260)"
else
  say "STOP: mini_dry.sh failed rc=$drc (see $R/waiter.out): the study did not run; the candidate kit starts now"
fi
export CAND_UNTIL=$(date -d '+13 hours' '+%F %H:%M')
say "handing over to the candidate kit (CAND_UNTIL $CAND_UNTIL), as after_crateoltp.sh would have: fetch, check --net, queue"
bash "$K/cand.sh" fetch >> "$C/after.out" 2>&1 || { say "STOP: fetch failed or was refused (see $C/after.out); nothing built"; exit 4; }
bash "$K/cand.sh" check --net >> "$C/after.out" 2>&1 || { say "STOP: check --net failed (see $C/after.out)"; exit 5; }
bash "$K/cand.sh" queue "$K/queue-post4.txt" >> "$C/after.out" 2>&1; rc=$?
say "the candidate queue ended rc=$rc; the table is in $C/queue/<id>/SUMMARY.md"
