#!/usr/bin/env bash
# REMOVE WHEN: the campaign ends (December). night_queue.sh: the laptop timed queue (README.md here). Since 2026-10-23 (DECISIONS #209) it runs at ANY hour: no 02:00-09:00 window.
# Started every 15 minutes by the systemd user timer laptop-night-queue.timer; one runner at a time (flock on .runner.lock, a second start does nothing) and a start with nothing to run exits silently.
# Runs the studies of queue.txt one after another (a study = a folder in repros/ with run_ab.sh, resumable, honouring $NIGHT_DEADLINE; its timed rounds take night_lib.sh's lock, quiet gate and thermal gate).
# NIGHT_DEADLINE is a ROLLING deadline: runner start + NIGHT_WINDOW_H hours (default 12). The study stops starting rounds then and exits 75; the runner exits; the next timer start (at most 15 min later) gets a fresh deadline and the study resumes (finished runs are skipped).
# Queue line: `<folder> [KEY=VALUE ...]` (the pairs go to the study's environment; OUT=ab2 reruns the study into ab2/; SCRIPT=name runs ./name instead of ./run_ab.sh, SCRIPT is read here and not passed on). `#` comments, blank lines ignored.
# Study id = folder, or folder@OUT. Marker files: skip/<id> (touch = leave out), state/<id>.DONE (`rc=N date note`; terminal: delete it to run the study again). STATUS.txt: one line per event.
# A study whose script (or the folder's run_ab.sh) already runs, started by hand or by another driver, is left alone for now (BUSY) and looked at again later; it shares the timed lock, so rounds interleave.
# Pins (2026-10-29): a study folder with PINS (or PINS.<OUT>, see tools/pin_check.py) is checked right before it starts; a moved pin writes skip/<id> with the STALE-PIN lines and logs `STALE <id>: ...`, an unreachable GitHub logs `PINCHECK-UNKNOWN <id>: ...` and the study starts anyway; NIGHT_PINCHECK=<script> replaces the checker.
# Env for dry runs (no timed claims): NIGHT_QUEUE, NIGHT_STATE, NIGHT_STATUS, NIGHT_SKIP, NIGHT_DEADLINE (epoch), NIGHT_WINDOW_H, NIGHT_DRY=1 (no gates), NIGHT_RUNNER_LOCK (default .runner.lock here).
set -u
Q=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$Q"); . "$Q/night_lib.sh"
QUEUE=${NIGHT_QUEUE:-$Q/queue.txt}; STATE=${NIGHT_STATE:-$Q/state}; STATUS=${NIGHT_STATUS:-$Q/STATUS.txt}; SKIP=${NIGHT_SKIP:-$Q/skip}; mkdir -p "$STATE" "$SKIP"
say() { echo "$(date '+%F %T') laptop-night $*" >> "$STATUS"; }
exec 6>"${NIGHT_RUNNER_LOCK:-$Q/.runner.lock}"; flock -n 6 || { echo "another night queue runner is active"; exit 0; }
alive_script() { # alive_script ABS_SCRIPT_PATH: 0 when some process runs "<shell> <that path>" (path absolute, or relative to the process's cwd). /proc, never pgrep (self-match).
  local p a s c; for p in /proc/[0-9]*; do [ -r "$p/cmdline" ] || continue; mapfile -d '' a < "$p/cmdline" 2> /dev/null || continue
    [ "${#a[@]}" -ge 2 ] || continue; case "${a[0]##*/}" in bash|sh|zsh|dash) ;; *) continue;; esac
    s=${a[1]}; case $s in /*) ;; *) c=$(readlink "$p/cwd" 2> /dev/null) || continue; s=$c/${s#./};; esac
    [ "$s" = "$1" ] && return 0
  done; return 1; }
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(night_now) + ${NIGHT_WINDOW_H:-12} * 3600 ))}
child=0; started=0; ran=0
trap '[ "$child" != 0 ] && kill -TERM -- -$child 2>/dev/null; say "STOPPED by signal"; exit 143' TERM INT
while :; do   # passes over the queue until a pass runs nothing (a study that was BUSY in pass 1 may be free in pass 2)
  pass=0
  while read -r folder rest; do
    case "$folder" in ''|'#'*) continue;; esac
    id=$folder; out=; script=run_ab.sh; env_kv=
    for kv in $rest; do case $kv in OUT=*) out=${kv#OUT=}; id=$folder@$out; env_kv="$env_kv $kv";; SCRIPT=*) script=${kv#SCRIPT=};; *) env_kv="$env_kv $kv";; esac; done
    fid=${id//\//_}   # state/skip file name (a folder token may hold a slash)
    [ -e "$STATE/$fid.DONE" ] && continue
    [ -e "$SKIP/$fid" ] && continue
    [ "$(night_now)" -ge "$NIGHT_DEADLINE" ] && { [ $started = 1 ] && say "DEADLINE reached before $id: the next runner start resumes"; exit 0; }
    [ -f "$R/$folder/$script" ] || { [ $started = 1 ] || { say "START deadline $(date -d @$NIGHT_DEADLINE '+%F %H:%M')"; started=1; }; say "FAIL $id: $R/$folder/$script missing"; echo "rc=127 $(date '+%F %T') $script missing" > "$STATE/$fid.DONE"; continue; }
    if alive_script "$R/$folder/$script" || alive_script "$R/$folder/run_ab.sh"; then continue; fi   # BUSY: someone else runs it now; not logged (the timer comes back every 15 min)
    if [ -e "$R/$folder/PINS" ] || { [ -n "$out" ] && [ -e "$R/$folder/PINS.$out" ]; }; then   # run-time pin check (OPEN-ITEMS #90, tools/pin_check.py): 3 = a pin moved: skip marker, next study; 4 = could not check: start anyway
      pc=$(python3 -I "${NIGHT_PINCHECK:-$R/../tools/pin_check.py}" "$R/$folder" ${out:+--out "$out"} < /dev/null 2>&1); prc=$?
      case $prc in
        3) { echo "$(date '+%F %T') STALE (pin_check, delete this file to run the study)"; printf '%s\n' "$pc"; } > "$SKIP/$fid"; say "STALE $id: $(printf '%s\n' "$pc" | grep -m1 '^STALE-PIN' | cut -c1-200)"; continue;;
        4) say "PINCHECK-UNKNOWN $id: $(printf '%s\n' "$pc" | head -n1 | cut -c1-200)";;
      esac
    fi
    [ $started = 1 ] || { say "START deadline $(date -d @$NIGHT_DEADLINE '+%F %H:%M'), queue $(grep -cvE '^\s*(#|$)' "$QUEUE" 2>/dev/null || echo 0) line(s)"; started=1; }
    say "RUN $id"; ran=1; pass=1
    NTMP=$HOME/build-scratch/tmp/night-$fid; mkdir -p "$NTMP"   # 2026-10-30: host-run tools of the study take scratch from disk, not tmpfs /tmp (a queue line can still override TMPDIR=; Java ignores it)
    ( cd "$R/$folder" && exec setsid env TMPDIR="$NTMP" $env_kv NIGHT_DEADLINE=$NIGHT_DEADLINE bash "./$script" < /dev/null >> night.log 2>&1 ) & child=$!
    wait $child; rc=$?; child=0
    case $rc in
      0)  echo "rc=0 $(date '+%F %T') ALLDONE" > "$STATE/$fid.DONE"; say "DONE $id (see $folder/${out:-ab}/ab.txt, night_score.sh $id)";;
      75) if [ "$(night_now)" -ge $(( NIGHT_DEADLINE - 60 )) ]; then say "PAUSED $id at the deadline; the next runner start resumes it"; exit 0
          else echo "rc=75 $(date '+%F %T') paused before the deadline: see $folder/night.log" > "$STATE/$fid.DONE"; say "FAIL $id rc=75 before the deadline (marked DONE; delete state/$fid.DONE to retry)"; fi;;
      *)  echo "rc=$rc $(date '+%F %T') crashed or refused: see $folder/night.log" > "$STATE/$fid.DONE"; say "FAIL $id rc=$rc (marked DONE; delete state/$fid.DONE to retry)";;
    esac
  done < "$QUEUE"
  [ $pass = 1 ] || break
done
[ $ran = 1 ] && say "QUEUE EMPTY: nothing left to run (or the rest is running elsewhere)"
exit 0
