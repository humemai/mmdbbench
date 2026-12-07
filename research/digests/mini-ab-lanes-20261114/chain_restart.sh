#!/usr/bin/env bash
# chain_restart.sh (2026-11-15; REMOVE WHEN: E2 of the mini has PASSed or the owner stopped the chain). ON THE MINI. The lane chain has a 14 h dead-man counted from the chain's FIRST start (state.json 'started'): E1 and E2L fit in it,
# E2 (12.3 to 38.7 h by hours.py) does not, so E2 stops at its next run boundary with exit 75 (HOLD) and the chain says 'run the waiter again to resume' (PASS steps are skipped, E2 resumes at its last finished run).
# This script does that ONCE: when the chain waiter's end line shows rc=75 it starts qual/after_lean_then_lanes.sh again with CHAIN_MAX_HOURS=$RESTART_MAX_HOURS (default 70), which moves the dead-man to the first start + 70 h
# (2026-11-18 about 04:17 UTC), before the post4 paper reruns (go or no-go 2026-11-19). On any other rc it does nothing: 0 = every step PASS (done), 1 = a step FAILED (the owner reads chain-summary.md). It also does nothing
# when ~/ab-qual/HOLD, ~/ab-lanes-qual/HOLD, ~/ab-lanes-qual/chain/STOP or $W/RESTART.cancel exist (a higher-priority job holds the host). Wait limit RESTART_WAIT_MAX_S (default 108000 s = 30 h): then EXPIRED, nothing starts.
# Start (on the mini): mkdir -p ~/chain-restart && cd ~/chain-restart && setsid nohup bash ~/ab-lanes-qual/qual/chain_restart.sh > waiter.out 2>&1 < /dev/null & echo $! > waiter.pid       Cancel: touch ~/chain-restart/RESTART.cancel
set -u
S=${MINI_STATUS:-$HOME/STATUS.txt}; R=$HOME/ab-lanes-qual; W=${CHAIN_RESTART_DIR:-$HOME/chain-restart}
say() { echo "[$(date -Is)] CHAIN RESTART $*" >> "$S"; }
mkdir -p "$W" || exit 2
exec 7> "$HOME/chain-restart.lock"; flock -n 7 || { say "REFUSED: another chain_restart.sh holds ~/chain-restart.lock"; exit 2; }
[ -f "$R/qual/after_lean_then_lanes.sh" ] || { say "REFUSED: no $R/qual/after_lean_then_lanes.sh"; exit 2; }
rm -f "$W/RESTART.cancel"
count() { { grep -a -c 'LANECHAIN WAITER lane_chain.py ended rc=' "$S" 2> /dev/null || true; } | head -n 1; }
base=$(count); end=$(( $(date +%s) + ${RESTART_WAIT_MAX_S:-108000} ))
say "armed: waits for the next chain end line (now $base such lines); on rc=75 it restarts the chain waiter with CHAIN_MAX_HOURS=${RESTART_MAX_HOURS:-70}; cancel: touch $W/RESTART.cancel"
while :; do
  [ ! -e "$W/RESTART.cancel" ] || { say "CANCELLED: nothing restarts"; exit 0; }
  [ "$(date +%s)" -lt "$end" ] || { say "EXPIRED without a chain end line: nothing restarts"; exit 3; }
  n=$(count)
  if [ "${n:-0}" -gt "${base:-0}" ]; then break; fi
  sleep 60
done
line=$(grep -a 'LANECHAIN WAITER lane_chain.py ended rc=' "$S" | tail -n 1)
rc=$(printf '%s' "$line" | sed -n 's/.*ended rc=\([0-9]*\).*/\1/p')
say "the chain ended with rc=${rc:-unknown}"
[ "${rc:-}" = 75 ] || { say "rc is not 75 (held by the dead-man): nothing restarts"; exit 0; }
for f in "$HOME/ab-qual/HOLD" "$R/HOLD" "$R/chain/STOP" "$W/RESTART.cancel"; do [ ! -e "$f" ] || { say "$f exists: nothing restarts"; exit 0; }; done
say "restarting the chain waiter with CHAIN_MAX_HOURS=${RESTART_MAX_HOURS:-70} (PASS steps are skipped, E2 resumes at its last finished run)"
( cd "$R/chain" && CHAIN_MAX_HOURS=${RESTART_MAX_HOURS:-70} setsid nohup bash "$R/qual/after_lean_then_lanes.sh" > waiter.restart.out 2>&1 < /dev/null & echo $! > waiter.pid )
say "the chain waiter is armed again (pid $(cat "$R/chain/waiter.pid" 2> /dev/null))"
