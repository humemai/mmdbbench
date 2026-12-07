#!/usr/bin/env bash
# post2_after_handover.sh (NEW file, never edits a running script): waits for the catch-up handover (STATUS line 'CATCHUP AFTER13 HANDOVER done'),
# runs the post2 rerun driver in the foreground, and on rc 0 removes POST2.hold so seq_relaunch49.sh starts qC49. On rc != 0 the hold stays (its own deadline
# frees the comparators after 48 h) and the parent decides. Needs: POST2.hold, ~/POST2.go, ~/stages-2611c/post2/run_post2.sh.
# Start: cd ~/stages-2611c && setsid nohup bash post2/post2_after_handover.sh > post2/after_handover.out 2>&1 < /dev/null & echo $! > post2/after_handover.pid
# Cancel: touch post2/POST2.cancel (hold removed, nothing started).
set -u
export PATH="$HOME/.local/bin:$PATH"
BASE=$HOME/stages-2611c; P=$BASE/post2; S=$HOME/STATUS.txt; HOLD=$BASE/POST2.hold; GO=${POST2_GO:-$HOME/POST2.go}; RUN=$P/run_post2.sh
STARTED=$P/.waiter-started; CANCEL=$P/POST2.cancel
DEADLINE_S=$(date -d "${POST2_DEADLINE:-2026-11-22T00:00:00+09:00}" +%s) || exit 2
say() { echo "[$(date -Is)] POST2 WAITER $*" >> "$S"; }
exec 7> "$P/.waiter.lock"; flock -n 7 || { say "REFUSED: another waiter holds $P/.waiter.lock"; exit 2; }
[ -e "$HOLD" ] && [ -e "$GO" ] && [ -f "$RUN" ] || { say "REFUSED: needs $HOLD, $GO and $RUN"; exit 2; }
[ ! -e "$STARTED" ] || { say "REFUSED: started once already ($STARTED)"; exit 2; }
rm -f "$CANCEL"
# 2026-11-11: the first version wrote the trigger phrase into its own armed message and read it back as the handover, so the driver started at once.
# The armed message no longer contains any trigger text, the offset is taken after it, and every pattern needs the "] CATCHUP AFTER13 " prefix of a real STATUS line.
say "armed: waits for the catch-up handover line; then $RUN; deadline $(date -d "@$DEADLINE_S" -Is)"
off=$(wc -l < "$S")
while :; do
  [ ! -e "$CANCEL" ] || { rm -f "$HOLD"; say "CANCELLED: hold removed, nothing started"; exit 0; }
  [ "$(date +%s)" -lt "$DEADLINE_S" ] || { rm -f "$HOLD"; say "EXPIRED: no handover before the deadline, hold removed, nothing started"; exit 1; }
  new=$(tail -n +"$((off + 1))" "$S")
  case "$new" in
    *"] CATCHUP AFTER13 HANDOVER done: "*) break ;;
    *"] CATCHUP AFTER13 NO HANDOVER"*|*"] CATCHUP AFTER13 HANDOVER STOPPED"*|*"] CATCHUP AFTER13 HANDOVER FAILED"*|*"] CATCHUP AFTER13 EXPIRED"*|*"] CATCHUP AFTER13 NOSTART"*)
      say "the catch-up did not hand over: hold kept, rerun NOT started, the parent decides"; exit 3 ;;
  esac
  sleep "${POST2_POLL_S:-60}"
done
date -Is > "$STARTED"
say "handover seen: starting the post2 rerun driver"
( cd "$P" && POST2_GO="$GO" bash "$RUN" 7>&- >> post2_driver.out 2>&1 < /dev/null )
rc=$?
if [ "$rc" = 0 ]; then rm -f "$HOLD"; say "rerun finished rc=0: hold removed, comparators start from qC49"
else say "rerun ended rc=$rc: hold KEPT (seq_relaunch49.sh frees itself after its deadline), the parent decides"; exit "$rc"; fi
