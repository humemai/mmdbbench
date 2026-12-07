#!/usr/bin/env bash
# post3_after_idle.sh <stage id in flight, e.g. qC49>   (NEW file, never edits a running script; variant of post3_after_stage.sh, 2026-11-14)
# DIFFERENCE: the comparator stage qC49 has 28 cells and runs for a day or more, so waiting for its ALL-DONE is not an option. Here the STAGE's own bash
# (`bash qC49.sh`) is held with SIGSTOP (POST3_LOOP_SCRIPT=qC49.sh makes post3_hold.sh target it): the cell in flight is a child process (runner.py) and
# runs to its end unharmed; the stopped stage starts no next cell. The waiter starts the driver when the stage has no live child and no runner.py is
# alive (a zombie child of the stopped stage does not count); on rc 0 it sends SIGCONT to the stage, which goes on with its next cell.
# Arm it AFTER `POST3_LOOP_SCRIPT=qC49.sh bash post3_hold.sh hold --apply` (it refuses when the chain loop is not stopped, so the mini can never run the rerun beside a chain that goes on).
# It waits for the in-flight CELL to end (see above), then runs the post3 driver in the
# foreground; on rc 0 it releases the held stage (POST3_AUTO_RELEASE=0 turns that off); on rc != 0 the hold is KEPT (its watchdog frees the chain after
# POST3_HOLD_MAX_S) and the parent decides. Needs ~/POST3.go (the owner's go: a file only he writes), post3/run_post3.sh.
# Start: cd ~/stages-2611c/post3 && setsid nohup bash post3_after_idle.sh qC49 > after_stage.out 2>&1 < /dev/null & echo $! > after_stage.pid
# Cancel: touch ~/stages-2611c/post3/POST3.cancel (the waiter exits and starts nothing; the hold stays until release).
set -u
AFTER=${1:-}
[[ "$AFTER" =~ ^q[A-Z]+[0-9]+$ ]] || { echo "usage: post3_after_idle.sh <stage id, e.g. qC49>" >&2; exit 64; }
export PATH="$HOME/.local/bin:$PATH"
export POST3_LOOP_SCRIPT=${POST3_LOOP_SCRIPT:-$AFTER.sh}   # post3_hold.sh then targets the stage bash, not the chain loop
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
say "armed: waits for the cell in flight of $AFTER to end (the stage bash is held); then $RUN; wait limit ${POST3_WAIT_MAX_S:-21600} s"
off=$(wc -l < "$S")
while :; do
  [ ! -e "$CANCEL" ] || { say "CANCELLED: nothing started; the chain loop stays held until post3_hold.sh release"; exit 0; }
  [ "$(date +%s)" -lt "$DEADLINE_S" ] || { say "EXPIRED: $AFTER did not finish in time; nothing started; releasing the chain loop"; bash "$P3/post3_hold.sh" release --apply 2>&1 | tail -1 >> "$S"; POST3_FORCE_RELEASE=1 bash "$P3/post3_hold.sh" release --apply >> "$S" 2>&1; exit 1; }
  spid=$($PS_CMD | awk -v s="$AFTER.sh" '$4=="bash" && $5==s {print $1}')
  [ "$(printf '%s\n' "$spid" | grep -c .)" = 1 ] || { say "ABORT: expected exactly one 'bash $AFTER.sh', found: ${spid:-none}; nothing started"; exit 2; }
  if $PS_CMD | awk -v p="$spid" '$2==p && $3 !~ /^Z/ {n++} END{exit n>0}' && $PS_CMD | awk '$3 !~ /^Z/ && /runner\.py/ {f=1} END{exit f}'; then break; fi
  sleep "${POST3_POLL_S:-30}"
done
date -Is > "$STARTED"
say "the cell of $AFTER has ended (no runner.py, no live child of the held stage): starting the post3 driver"
( cd "$P3" && POST3_GO="$GO" bash "$RUN" 7>&- >> post3_driver.out 2>&1 < /dev/null )
rc=$?
if [ "$rc" = 0 ]; then
  say "rerun finished rc=0"
  if [ "${POST3_AUTO_RELEASE:-1}" = 1 ]; then POST3_FORCE_RELEASE=0 bash "$P3/post3_hold.sh" release --apply >> "$S" 2>&1 || say "release failed: the chain loop is still held (post3_hold.sh status)"; else say "auto release is off: the chain loop stays held"; fi
else say "rerun ended rc=$rc: hold KEPT (the watchdog frees the chain after its deadline), the parent decides"; exit "$rc"; fi
