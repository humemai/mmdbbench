#!/usr/bin/env bash
# pgage_driver.sh (NEW, 2026-11-14). ON THE MINI. Pattern of ~/stages-2611c/leanov/leanov_driver.sh. Runs the PG+AGE sf10 OLTP rerun: the stages of ORDER.txt (qPG01, qPG02, qPG03: rep 1, rep 2, rep 3), one after the other.
# Needs ~/PGAGESF10.go (the owner's go: a file only he writes), the kit's own SHA256SUMS to hold, and ~/comprerun-wt at HARNESS_SHA. Stops at the first stage that wrote an ABORT line or ended nonzero, and at the next stage
# boundary when ~/PGAGESF10.go is removed (a cell in flight is never touched) or when the dead-man deadline PGAGE_DEADLINE (epoch s, set by the waiter) has passed. A capped cell is a RESULT, not a stop: the stage's row check accepts it.
# After a stage with rep > 1 whose cells have no clean rep 1 (both capped), the driver skips it with a STATUS line instead of building images for nothing. Writes one line per finished stage into done.list.
# Nothing here reads or writes a live stage, a rep-state file of the paper chains, or another study's worktree. Never edit this file while it runs (FILE.new + bash -n + mv).
set -u
D=$(cd "$(dirname "$0")" && pwd); S=${MINI_STATUS:-$HOME/STATUS.txt}; GOF=${PGAGE_GO:-$HOME/PGAGESF10.go}
REPSTATE=${PGAGE_REPSTATE:-$HOME/rep-state-2026-11-e85469273-pgagesf10.tsv}; WT=${PGAGE_WT:-$HOME/comprerun-wt}
say() { echo "[$(date -Is)] PGAGE driver: $*" >> "$S"; }
[ -f "$GOF" ] || { say "REFUSED: no $GOF (the owner's go)"; exit 2; }
( cd "$D" && sha256sum -c --quiet SHA256SUMS ) > /dev/null 2>&1 || { say "REFUSED: SHA256SUMS of $D does not hold"; exit 2; }
H=$(head -n 1 "$D/HARNESS_SHA")
git -C "$WT" rev-parse HEAD > /dev/null 2>&1 && [ "$(git -C "$WT" rev-parse HEAD)" = "$H" ] || { say "REFUSED: $WT is not a worktree at $H"; exit 2; }
say "start: $(grep -c . "$D/ORDER.txt") stage(s) of $D/ORDER.txt, harness ${H:0:10}, deadline ${PGAGE_DEADLINE:-none}"
while read -r id; do
  [ -n "$id" ] || continue
  [ -f "$GOF" ] || { say "STOPPED at the stage boundary before $id: $GOF was removed"; exit 3; }
  [ -z "${PGAGE_DEADLINE:-}" ] || [ "$(date +%s)" -lt "$PGAGE_DEADLINE" ] || { say "STOPPED at the stage boundary before $id: the dead-man deadline has passed"; exit 5; }
  rep=$((10#${id#qPG}))
  if [ "$rep" -gt 1 ] && ! { grep -qxF -e "l2/sf10/pgage_graph/oltp"$'\t'1$'\t'ok "$REPSTATE" 2> /dev/null || grep -qxF -e "l2/sf10/pgage_graph/oltp strict"$'\t'1$'\t'ok "$REPSTATE" 2> /dev/null; }; then
    say "$id skipped: neither cell has a clean rep 1 (rep 1 first; a capped rep 1 is a valid result), so rep $rep does not run"
    echo "$id" >> "$D/done.list"
    continue
  fi
  n0=$(grep -c "\] $id ABORT" "$S" 2> /dev/null)
  say "$id starts"
  bash "$D/$id.sh" < /dev/null; rc=$?
  n1=$(grep -c "\] $id ABORT" "$S" 2> /dev/null)
  if [ "$rc" -ne 0 ] || [ "$n1" -gt "$n0" ]; then say "STOP: $id rc=$rc, $((n1 - n0)) ABORT line(s); the next stages do not run"; exit 4; fi
  grep -qa "\] $id NOSTART" "$S" 2> /dev/null && [ ! -f "$GOF" ] && { say "STOP: $id did not start ($GOF removed)"; exit 3; }
  echo "$id" >> "$D/done.list"
  say "$id done"
done < "$D/ORDER.txt"
say "finished: every stage of ORDER.txt ran or was skipped by the rep gate"
