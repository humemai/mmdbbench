#!/usr/bin/env bash
# after_lean_then_pgage.sh (2026-11-14, NEW; REMOVE WHEN: the PG+AGE sf10 OLTP rows are landed). ON THE MINI. Pattern of repros/native-update-bisect-20261114/mini/after_oltp_then_study.sh and of ~/stages-2611c/leanov/after_bisect_study_leanov.sh:
# waits until the served-ArcadeDB lean rerun is over (its last stage qLN03 is in leanov/done.list, or the lean driver's STATUS lines say "qLN03 done", finished, STOP, STOPPED or REFUSED; NOTE the lean driver as read on 2026-11-14 writes NO done.list, so the STATUS
# lines are the signal that fires), nothing runs (no campaign stage, runner, driver, waiter of the lean rerun, lane chain, candidate build) and the lane kit's guard prints 'guard: clean'. Then pgage_driver.sh runs the PG+AGE sf10 stages in the foreground
# under a dead-man (PGAGE_MAX_HOURS, default from `stage-pgage-sf10.sh hours`: 18 h; outer timeout = hours + 1 h).
# One STATUS line per step ("PGAGE WAITER ..."). It takes ~/pgagesf10.lock so two copies can never be armed.
# THE MARKER CONTRACT (another waiter, the lane qualification chain, waits for it):
#   $D/ARMED  written when this waiter is armed (pid and time); stays after the end.
#   $D/DONE   written ONCE, atomically (DONE.new then mv), by this waiter's EXIT trap, only after the driver and everything it started has ended; one line: "<ISO time> <outcome> driver_rc=<n>".
#             outcome: finished (driver rc 0: every stage ran or was skipped by the rep gate), stopped (driver rc not 0: an ABORT, a STOP, a removed go or the deadline at a stage boundary; read STATUS), deadman (the outer timeout killed it),
#             cancelled (AFTER.cancel, nothing ran), expired (wait limit, nothing ran), failed (this waiter itself stopped on an error). Arming removes an old DONE and AFTER.cancel. A kill -9 of the waiter leaves no DONE: check ARMED and the pid.
#   Rule for the other waiter: if $D/ARMED exists and $D/DONE does not, this job is pending or running: do not start. Start only when DONE exists (any outcome) or ARMED does not exist.
# Start (ABSOLUTE path on purpose: the guard of every other waiter then sees this one as campaign work, "a script under a campaign stage folder", and refuses while it is armed):
#   cd ~/stages-2611c/pgagesf10 && setsid nohup bash ~/stages-2611c/pgagesf10/after_lean_then_pgage.sh > waiter.out 2>&1 < /dev/null & echo $! > waiter.pid
# Cancel: touch ~/stages-2611c/pgagesf10/AFTER.cancel (nothing starts; DONE says cancelled). A running job stops at its next stage boundary when ~/PGAGESF10.go is removed; a cell in flight is never touched.
# Wait limit PGAGE_WAIT_MAX_S (default 43200 s = 12 h): then EXPIRED and nothing starts. Needs ~/PGAGESF10.go (the owner's go) and the installed kit (stage-pgage-sf10.sh install).
set -u
D=$(cd "$(dirname "$0")" && pwd); S=${MINI_STATUS:-$HOME/STATUS.txt}; GOF=${PGAGE_GO:-$HOME/PGAGESF10.go}
LD=${LEANOV_DIR:-$HOME/stages-2611c/leanov}; LAST=${LEAN_LAST:-qLN03}; GUARD=${PGAGE_GUARD:-$HOME/studies/native-update-bisect-20261114/kit/lanes.py}
MAXH=${PGAGE_MAX_HOURS:-18}; POLL=${PGAGE_POLL_S:-60}
say() { echo "[$(date -Is)] PGAGE WAITER $*" >> "$S"; }
OUTCOME=failed; DRC=-; ARMED=0
finish() {
  [ "$ARMED" = 1 ] || return 0
  printf '%s %s driver_rc=%s\n' "$(date -Is)" "$OUTCOME" "$DRC" > "$D/DONE.new" && mv "$D/DONE.new" "$D/DONE" && say "DONE written: $OUTCOME (driver rc $DRC), $D/DONE"
}
trap finish EXIT
trap 'exit 143' TERM INT HUP
exec 7> "$HOME/pgagesf10.lock"; flock -n 7 || { say "REFUSED: another waiter holds ~/pgagesf10.lock"; exit 2; }
[ -f "$D/pgage_driver.sh" ] && [ -f "$D/SHA256SUMS" ] && [ -f "$D/ORDER.txt" ] || { say "REFUSED: the kit is not installed in $D (stage-pgage-sf10.sh install)"; exit 2; }
[ -f "$GOF" ] || { say "REFUSED: no $GOF (the owner's go)"; exit 2; }
[ -f "$GUARD" ] || { say "REFUSED: no guard at $GUARD"; exit 2; }
rm -f "$D/AFTER.cancel" "$D/DONE" "$D/DONE.new"
printf '%s pid=%s\n' "$(date -Is)" "$$" > "$D/ARMED.new" && mv "$D/ARMED.new" "$D/ARMED" && ARMED=1
end=$(( $(date +%s) + ${PGAGE_WAIT_MAX_S:-43200} ))
busy() { ps -eo args= | grep -Eq "^bash (~/stages-2611c/[a-z0-9]+/(native/|jvm/)?)?q[A-Z]+[0-9]+\.sh|[r]unner\.py|[r]un_crateoltp|[r]un_post[23]|[l]eanov_driver|[a]fter_bisect_study_leanov|[l]ane_chain\.py|[c]and\.sh|[p]gage_driver"; }
lean_over() {
  grep -qxE "(native/|jvm/)?${LAST}(\.sh)?" "$LD/done.list" 2> /dev/null && return 0
  grep -a '\] LEANOV driver:' "$S" 2> /dev/null | tail -n 1 | grep -Eq "LEANOV driver: (${LAST} done|finished|STOP|STOPPED|REFUSED)"
}
say "armed: waits for the lean rerun to end (${LAST} in $LD/done.list, or the lean driver's '${LAST} done', finished or STOP line in STATUS) with nothing running, then the guard clean, then pgage_driver.sh (dead-man ${MAXH} h); wait limit ${PGAGE_WAIT_MAX_S:-43200} s; cancel: touch $D/AFTER.cancel; marker $D/DONE"
while :; do
  [ ! -e "$D/AFTER.cancel" ] || { OUTCOME=cancelled; say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { OUTCOME=expired; say "EXPIRED: the lean rerun did not end and the mini did not go idle in time; nothing started"; exit 3; }
  if lean_over && ! busy; then break; fi
  sleep "$POLL"
done
say "the lean rerun is over and nothing runs: waiting for the guard to print clean"
lastsay=0
while :; do
  [ ! -e "$D/AFTER.cancel" ] || { OUTCOME=cancelled; say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { OUTCOME=expired; say "EXPIRED: the guard did not print clean in time; nothing started"; exit 3; }
  g=$(python3 -I "$GUARD" guard 2>&1) && printf '%s\n' "$g" | grep -qx 'guard: clean' && break
  now=$(date +%s)
  if [ $((now - lastsay)) -ge 7200 ]; then say "the guard refuses, nothing starts: $(printf '%s\n' "$g" | grep '^REFUSED' | head -n 3 | cut -c1-200 | tr '\n' '|')"; lastsay=$now; fi
  sleep "$POLL"
done
export PGAGE_DEADLINE=$(( $(date +%s) + MAXH * 3600 ))
say "the guard is clean: pgage_driver.sh now (stages qPG01 to qPG03; dead-man ${MAXH} h, no stage starts after $(date -d "@$PGAGE_DEADLINE" -Is); driver log $D/driver.out)"
timeout -k 300 $(( MAXH * 3600 + 3600 )) bash "$D/pgage_driver.sh" >> "$D/driver.out" 2>&1; DRC=$?
case "$DRC" in 0) OUTCOME=finished ;; 124|137) OUTCOME=deadman ;; *) OUTCOME=stopped ;; esac
say "pgage_driver.sh ended rc=$DRC ($OUTCOME); $(grep -a '\] PGAGE driver:' "$S" | tail -n 1 | cut -c1-200)"
exit 0
