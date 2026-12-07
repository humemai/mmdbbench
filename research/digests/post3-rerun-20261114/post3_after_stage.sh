#!/usr/bin/env bash
# post3_after_stage.sh <stage id in flight, e.g. qC49>   (NEW file, never edits a running script; modeled on post2_after_handover.sh)
# Arm it AFTER `post3_hold.sh hold --apply` (it refuses when the chain loop is not stopped, so the mini can never run the rerun beside a chain that goes on).
# It waits for the in-flight stage's ALL-DONE marker AND for no timed stage process (q<letters><digits>.sh) to be alive, then runs the post3 driver in the
# foreground; on rc 0 it releases the chain loop (POST3_AUTO_RELEASE=0 turns that off); on rc != 0 the hold is KEPT (its watchdog frees the chain after
# POST3_HOLD_MAX_S) and the parent decides. Needs ~/POST3.go (the owner's go: a file only he writes), post3/run_post3.sh.
# Start: cd ~/stages-2611c/post3 && setsid nohup bash post3_after_stage.sh qC49 > after_stage.out 2>&1 < /dev/null & echo $! > after_stage.pid
# Cancel: touch ~/stages-2611c/post3/POST3.cancel (the waiter exits and starts nothing; the hold stays until release).
set -u
AFTER=${1:-}
[[ "$AFTER" =~ ^q[A-Z]+[0-9]+$ ]] || { echo "usage: post3_after_stage.sh <stage id, e.g. qC49>" >&2; exit 64; }
export PATH="$HOME/.local/bin:$PATH"
S=${POST3_STATUS:-$HOME/STATUS.txt}; P3=${POST3_DIR:-$HOME/stages-2611c/post3}; GO=${POST3_GO:-$HOME/POST3.go}; RUN=$P3/run_post3.sh
PS_CMD=${POST3_PS_CMD:-ps -eo pid=,ppid=,stat=,args=}
CANCEL=$P3/POST3.cancel; STARTED=$P3/.waiter-started
DEADLINE_S=$(( $(date +%s) + ${POST3_WAIT_MAX_S:-21600} ))   # 6 h to wait for the in-flight stage
say() { echo "[$(date -Is)] POST3 WAITER $*" >> "$S"; }
exec 7> "$P3/.waiter.lock"; flock -n 7 || { say "REFUSED: another waiter holds $P3/.waiter.lock"; exit 2; }
[ -e "$GO" ] && [ -f "$RUN" ] || { say "REFUSED: needs $GO and $RUN"; exit 2; }
[ ! -e "$STARTED" ] || { say "REFUSED: started once already ($STARTED)"; exit 2; }
loop=$(bash "$P3/post3_hold.sh" status 2>&1) || { say "REFUSED: no chain loop: $loop"; exit 2; }
case "$loop" in *"stat T"*) ;; *) say "REFUSED: the chain loop is not held (run post3_hold.sh hold --apply first): $loop"; exit 2 ;; esac
inflight=$($PS_CMD | awk '$4=="bash" && $5 ~ /^q[A-Z]+[0-9]+\.sh$/ {print $5}' | sed 's/\.sh$//' | tr '\n' ' ')
case " $inflight " in *" $AFTER "*) ;; *) say "REFUSED: $AFTER is not the stage in flight (in flight: ${inflight:-none})"; exit 2 ;; esac
rm -f "$CANCEL"
say "armed: waits for '$AFTER ALL-DONE' and no timed stage process; then $RUN; wait limit ${POST3_WAIT_MAX_S:-21600} s; chain loop is held"
off=$(wc -l < "$S")
while :; do
  [ ! -e "$CANCEL" ] || { say "CANCELLED: nothing started; the chain loop stays held until post3_hold.sh release"; exit 0; }
  [ "$(date +%s)" -lt "$DEADLINE_S" ] || { say "EXPIRED: $AFTER did not finish in time; nothing started; releasing the chain loop"; bash "$P3/post3_hold.sh" release --apply 2>&1 | tail -1 >> "$S"; POST3_FORCE_RELEASE=1 bash "$P3/post3_hold.sh" release --apply >> "$S" 2>&1; exit 1; }
  if tail -n +"$((off + 1))" "$S" | grep -qx "$AFTER ALL-DONE" && [ -z "$($PS_CMD | awk '$4=="bash" && $5 ~ /^q[A-Z]+[0-9]+\.sh$/ {print $5}')" ]; then break; fi
  sleep "${POST3_POLL_S:-30}"
done
date -Is > "$STARTED"
say "$AFTER finished and no timed stage is alive: starting the post3 driver"
( cd "$P3" && POST3_GO="$GO" bash "$RUN" 7>&- >> post3_driver.out 2>&1 < /dev/null )
rc=$?
if [ "$rc" = 0 ]; then
  say "rerun finished rc=0"
  if [ "${POST3_AUTO_RELEASE:-1}" = 1 ]; then POST3_FORCE_RELEASE=0 bash "$P3/post3_hold.sh" release --apply >> "$S" 2>&1 || say "release failed: the chain loop is still held (post3_hold.sh status)"; else say "auto release is off: the chain loop stays held"; fi
else say "rerun ended rc=$rc: hold KEPT (the watchdog frees the chain after its deadline), the parent decides"; exit "$rc"; fi
