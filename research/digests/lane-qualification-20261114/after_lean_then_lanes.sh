#!/usr/bin/env bash
# after_lean_then_lanes.sh (2026-11-14, NEW; REMOVE WHEN: the lane qualification of the mini is recorded). ON THE MINI. Pattern of repros/native-update-bisect-20261114/mini/after_oltp_then_study.sh and of
# ~/stages-2611c/leanov/after_bisect_study_leanov.sh: waits until the served-ArcadeDB lean rerun is over (its driver leanov_driver.sh has ended, and its last stage is in leanov/done.list or the driver's newest STATUS line says
# finished, STOP or STOPPED), until nothing runs (no campaign stage, runner, driver, lean driver, bisect waiter), until the lane kit's guard prints 'guard: clean', and until the candidate build queue is still OFF
# (~/cand-builds/STOP exists). Then lane_chain.py runs, in order: prep, variants, preflight, E4a, E1 (with its solo bracket), E2L, E2, each step stopping the chain at the first FAIL with the reason, one LANECHAIN line per step
# in ~/STATUS.txt, and a summary file at the end. A 14 h dead-man (CHAIN_MAX_HOURS): no step starts after it and E2L and E2 stop at their next run boundary; start the waiter again to resume (PASS steps are skipped).
# The kit, the profiles and the qualification files must already be staged (LANE_REMOTE_DIR=ab-lanes-qual bash remote.sh stage on the laptop: it copies only and starts no job).
# Start (on the mini):  cd ~/ab-lanes-qual/chain && setsid nohup bash ~/ab-lanes-qual/qual/after_lean_then_lanes.sh > waiter.start.out 2>&1 < /dev/null & echo $! > waiter.pid
# Cancel: touch ~/ab-lanes-qual/chain/AFTER.cancel (nothing starts; a running chain stops at its next step: touch ~/ab-lanes-qual/chain/STOP for that). Wait limit CHAIN_WAIT_MAX_S (default 43200 s = 12 h): then EXPIRED, nothing starts.
# Emergency: bash ~/ab-lanes-qual/lanes.sh kill-switch on (every lane stops within seconds). A higher-priority job (the post4 paper reruns) takes the host with: touch ~/ab-qual/HOLD (E2L and E2 end at the next run).
set -u
R=${CHAIN_ROOT:-$HOME/ab-lanes-qual}; Q=${CHAIN_QUAL:-$R/qual}; CH=$R/chain
D=${LEANOV_DIR:-$HOME/stages-2611c/leanov}; LAST=${LEAN_LAST:-qLN03}; S=${MINI_STATUS:-$HOME/STATUS.txt}
say() { echo "[$(date -Is)] LANECHAIN WAITER $*" >> "$S"; }
mkdir -p "$CH" || exit 2
exec 7> "$HOME/lanechain.lock"; flock -n 7 || { say "REFUSED: another lane chain waiter holds ~/lanechain.lock"; exit 2; }
[ -f "$Q/lane_chain.py" ] && [ -f "$R/lanes.py" ] && [ -f "$R/lanes.sh" ] && [ -f "$R/profiles/mini.toml" ] && [ -d "$R/studies/pilot" ] || { say "REFUSED: the kit or the qualification files are not staged in $R (remote.sh stage on the laptop)"; exit 2; }
[ -e "$HOME/cand-builds/STOP" ] || { say "REFUSED: ~/cand-builds/STOP is missing: the candidate build queue could start beside the lanes (the owner keeps it off)"; exit 2; }
rm -f "$CH/AFTER.cancel"
end=$(( $(date +%s) + ${CHAIN_WAIT_MAX_S:-43200} ))
busy() { ps -eo args= | grep -Eq "^bash (~/stages-2611c/[a-z0-9]+/(native/|jvm/)?)?q[A-Z]+[0-9]+\.sh|[r]unner\.py|[r]un_crateoltp|[r]un_post3|[l]eanov_driver|[a]fter_bisect_study_leanov|[c]and\.sh"; }
lean_over() {
  grep -qxF "$LAST" "$D/done.list" 2> /dev/null && return 0
  grep -a '\] LEANOV driver:' "$S" 2> /dev/null | tail -n 1 | grep -Eq 'LEANOV driver: (finished|STOP|STOPPED|REFUSED)'
}
say "armed: waits for the lean rerun to end ($LAST in $D/done.list or the driver's finished or STOP line) with nothing running, then the guard clean, then lane_chain.py (dead-man ${CHAIN_MAX_HOURS:-14} h); wait limit ${CHAIN_WAIT_MAX_S:-43200} s; cancel: touch $CH/AFTER.cancel"
while :; do
  [ ! -e "$CH/AFTER.cancel" ] || { say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED: the lean rerun did not end and the mini did not go idle in time; nothing started"; exit 3; }
  if lean_over && ! busy; then break; fi
  sleep "${CHAIN_POLL_S:-60}"
done
say "the lean rerun is over and nothing runs: waiting for the guard to print clean"
lastsay=0
while :; do
  [ ! -e "$CH/AFTER.cancel" ] || { say "CANCELLED: nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED: the guard did not print clean in time; nothing started"; exit 3; }
  g=$(LANE_ROOT="$R" python3 -I "$R/lanes.py" guard 2>&1) && printf '%s\n' "$g" | grep -qx 'guard: clean' && break
  now=$(date +%s)
  if [ $((now - lastsay)) -ge 7200 ]; then say "the guard refuses, nothing starts: $(printf '%s\n' "$g" | grep '^REFUSED' | head -n 3 | cut -c1-200 | tr '\n' '|')"; lastsay=$now; fi
  sleep "${CHAIN_POLL_S:-60}"
done
MAXH=${CHAIN_MAX_HOURS:-14}
say "the guard is clean: lane_chain.py now (steps prep, variants, preflight, e4a, e1, e2l, e2; dead-man ${MAXH} h; summary $CH/chain-summary.md; per-step logs $CH/logs/)"
LANE_ROOT="$R" timeout -k 300 $(( MAXH * 3600 + 3600 )) python3 -I "$Q/lane_chain.py" run --root "$R" --qual "$Q" --status "$S" --max-hours "$MAXH" >> "$CH/chain.out" 2>&1; rc=$?
say "lane_chain.py ended rc=$rc (0 = every step PASS, 1 = a step FAILED, 75 = held by STOP, HOLD or the dead-man, 124 = the outer timeout); read $CH/chain-summary.md"
exit "$rc"
