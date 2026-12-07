#!/usr/bin/env bash
# REMOVE WHEN: the native-vs-JVM scale study is fetched and scored (then delete ~/ab-2610/repros/native-scale-20261022, wheels/native-scale, out/native-scale-20261022 on mini).
# queue_alone.sh: ONE waiting runner (sleep loop, no CPU) that starts the native-vs-JVM scale study in mini's WHOLE-MACHINE (alone) slot, without touching anything that runs there.
# Gate (all must hold at STABLE polls in a row, POLL s apart; checked again after the lock is taken):
#   1. no queue, driver or stage process alive (argv basename: lane_queue.sh, fallback_stage.sh, mini_driver*.sh, calib_aa.sh, qMA*/qP*/qR*.sh, *_job.sh, run_study.sh, run_ab.sh, plan.sh, scale_ab.py)  = every lane queue, the lanes A/A calibration and every stage have ended;
#   2. STATUS.txt (~/STATUS.txt) has the exact line "qMA06" + " ALL-DONE" (or `] STOPPED qMA06 by hand`)  = the main stage queue is done (as lanes/fallback_stage.sh waits);
#   3. no docker container at all (stage_lib's wait_alone ignores our own nightab-/jv402ab-/mab- containers; here they count too);
#   4. 1-min load < 1.0 (the same threshold as stage_lib.sh wait_alone).
# Then it takes lanes/fallback.lock (flock; the lane fallback jobs take turns on it) and runs tier 1 then tier 2 of plan.sh (cell by cell, same arguments as `plan.sh run N`), each cell through run_study.sh (quiet gate + thermal gate GATE_C per run, taskset -c 0-19).
# It owns the noise sampler for the duration (stage_lib start_sampler / stop_sampler) and ignores AB_DEADLINE on purpose (the study is the slot AFTER the stage window).
# Cancel: touch ~/ab-2610/conf/skip-native-scale (before the start: NOSTART written; running: the current cell is stopped at once, DONE rc=130) or touch ~/ab-2610/out/native-scale-20261022/abort. Kill this PID = the same as a stop (children are killed).
# Markers in the out dir: NOSTART (skip before the start) or DONE (`rc=N date note`). STATUS lines (~/STATUS.txt): `native-scale: ...` at arm, wait changes, START, each cell, END.
# Start from BASH (zsh nices a & job to 5):  setsid nohup bash ~/ab-2610/repros/native-scale-20261022/mini-study/queue_alone.sh > ~/ab-2610/out/native-scale-20261022/runner.out 2>&1 < /dev/null &
# `queue_alone.sh check` prints the gate state once and exits (starts nothing). Test hooks: NS_POLL, NS_STABLE, NS_STUDY_DIR, NS_TIERS, NS_MAXLOAD10, NS_NO_BUSY (laptop dry test in a fake HOME).
set -u
H=$(cd "$(dirname "$0")" && pwd); SD=${NS_STUDY_DIR:-$H}
# 2026-10-25: NS_SUFFIX=-r2 NS_CELLS="big-t8 big-t1" reruns those cells into out/native-scale-20261022-r2 (own ID, skip file, markers); both unset = the original study, unchanged
SUF=${NS_SUFFIX:-}
AB=$HOME/ab-2610; ID=native-scale$SUF; STUDY=native-scale-20261022$SUF; O=$AB/out/$STUDY; mkdir -p "$O"
. "$AB/lib/stage_lib.sh"   # env.sh, S (STATUS.txt), say, start_sampler, stop_sampler, guard
. "$AB/lanes/turbo_gate.sh"   # turbo_gate (2026-10-24); a missing file leaves it undefined and the gate refuses
export AB_DEADLINE=0
POLL=${NS_POLL:-60}; STABLE=${NS_STABLE:-3}; SKIP=$AB/conf/skip-native-scale$SUF
ROUNDS=${ROUNDS:-12}; MAX=${MAX:-20}; MINC=${MINC:-10}; TIERS=${NS_TIERS:-"1 2"}
WD=$AB/wheels/native-scale; LOG=$O/queue.log
qlog() { echo "$(date -Is) $*" >> "$LOG"; }

busy() { # prints the first foreign queue/driver/stage process, returns 0 when there is one
  local f a b
  [ -n "${NS_NO_BUSY:-}" ] && return 1   # test hook (fake-HOME dry test on a laptop that has its own jobs running)
  for f in /proc/[0-9]*/cmdline; do
    { mapfile -d '' -t a < "$f"; } 2>/dev/null || continue
    for b in "${a[0]:-}" "${a[1]:-}"; do b=${b##*/}
      case $b in lane_queue.sh|fallback_stage.sh|mini_driver*.sh|calib_aa.sh|qMA[0-9]*.sh|qP[0-9]*.sh|qR[0-9]*.sh|*_job.sh|run_study.sh|run_ab.sh|plan.sh|scale_ab.py)
        echo "${f#/proc/}: ${a[*]:0:3}" | cut -c1-160; return 0;; esac
    done
  done; return 1; }
gate_reason() { # returns 0 when the machine is free (prints nothing), else 1 with the reason
  local r l
  r=$(busy) && { echo "process alive: ${r%/cmdline}"; return 1; }
  grep -qx "qMA06 ALL""-DONE" "$S" 2>/dev/null || grep -q '\] STOPPED qMA06 by hand' "$S" 2>/dev/null || { echo "main stage queue not done (no qMA06 end marker in STATUS.txt)"; return 1; }
  [ -z "$(docker ps -q 2>/dev/null)" ] || { echo "docker container running"; return 1; }
  l=$(awk '{print int($1*10)}' /proc/loadavg); [ "$l" -lt "${NS_MAXLOAD10:-10}" ] || { echo "load*10 = $l (need < 10)"; return 1; }
  return 0; }
if [ "${1:-}" = check ]; then r=$(gate_reason) && echo "gate: FREE" || echo "gate: closed: $r"; exit 0; fi

stopped() { [ -e "$SKIP" ] || [ -e "$O/abort" ]; }
MARKED=0; SAMP=0; CP=""; END_NOTE=""
fin() { local rc=$?
  [ -n "$CP" ] && kill -0 "$CP" 2>/dev/null && { kill -TERM -- "-$CP" 2>/dev/null; sleep 3; kill -KILL -- "-$CP" 2>/dev/null; }
  [ -s "$O/t_start" ] && python3 -I -c 'import sys,json; t0=float(open(sys.argv[2]).read())-60
for l in open(sys.argv[1]):
    try:
        if json.loads(l)["ts"]>=t0: print(l,end="")
    except Exception: pass' "$NOISE" "$O/t_start" > "$O/noise-slice.jsonl" 2>/dev/null   # 2026-10-24: the noise slice of this run (as quant-matrix does); per-run throttle_ms is in <cell>/*.meta
  [ "$SAMP" = 1 ] && stop_sampler
  if [ "$MARKED" = 0 ]; then echo "rc=$rc $(date -Is) ${END_NOTE:-runner ended} wheels: $(cat "$O/wheels.sha256" 2>/dev/null | tr '\n' ' ')" > "$O/DONE"; say "$ID END rc=$rc: ${END_NOTE:-runner ended}; results $O"; fi; }
trap fin EXIT; trap 'END_NOTE="terminated by a signal"; exit 143' TERM INT HUP
echo $$ > "$O/runner.pid"
say "$ID: runner PID $$ armed (waits for: no queue/driver/stage process, the qMA06 end marker, no container, load < 1.0; then tier(s) $TIERS alone; cancel: conf/skip-native-scale), results $O"

# 1. wait for the whole machine
ok=0; last=""; t0=$SECONDS
while :; do
  if stopped; then echo "skipped by conf/skip-native-scale or out/abort before the start, $(date -Is)" > "$O/NOSTART"; MARKED=1; say "$ID: not started (skip file or abort)"; exit 0; fi
  if r=$(gate_reason); then ok=$((ok + 1)); [ "$ok" -ge "$STABLE" ] && break
  else ok=0; [ "$r" != "$last" ] && { qlog "waiting: $r"; last=$r; }
       [ $(( (SECONDS - t0) % 7200 )) -lt "$POLL" ] && say "$ID: waiting for the alone slot: $r"; fi
  sleep "$POLL"; done
# 2. lock shared with the lane fallback jobs, then re-check
exec 7> "$AB/lanes/fallback.lock"
until flock -w 30 7; do stopped && { echo "skipped while waiting for fallback.lock, $(date -Is)" > "$O/NOSTART"; MARKED=1; say "$ID: not started (skip file or abort)"; exit 0; }; done
if ! r=$(gate_reason); then qlog "gate closed again after the lock: $r"; exec 7>&-; trap - EXIT; exec bash "$0"; fi   # re-arm from the top
turbo_gate "$ID" || { echo "turbo is on or unreadable (no_turbo not 1), $(date -Is): set it to 1 and start queue_alone.sh again" > "$O/NOSTART"; MARKED=1; exit 0; }   # 2026-10-24: no timed start with turbo on
# 3. wheels: native = a CI wheel in wheels/native-scale/ci/ if one was put there, else the dev0 preview; pinned in wheel_native.path so a restart never mixes wheels
WHEEL_JVM=$(ls "$WD"/arcadedb_embedded-26.10.2-*.whl | head -1)
if [ -s "$O/wheel_native.path" ]; then WHEEL_NATIVE=$(cat "$O/wheel_native.path")
else WHEEL_NATIVE=$(ls -t "$WD"/ci/arcadedb_embedded_native-*.whl 2>/dev/null | head -1); [ -n "$WHEEL_NATIVE" ] || WHEEL_NATIVE=$(ls "$WD"/arcadedb_embedded_native-*.whl | head -1); echo "$WHEEL_NATIVE" > "$O/wheel_native.path"; fi
[ -r "$WHEEL_JVM" ] && [ -r "$WHEEL_NATIVE" ] || { END_NOTE="wheel missing ($WHEEL_JVM / $WHEEL_NATIVE)"; exit 3; }
sha256sum "$WHEEL_JVM" "$WHEEL_NATIVE" > "$O/wheels.sha256"; export WHEEL_JVM WHEEL_NATIVE OUT=$O
# 4. start
start_sampler; SAMP=1; guard & GUARD=$!
date +%s.%N > "$O/t_start"; say "$ID START: tier(s) $TIERS alone (taskset 0-19), jvm $(basename "$WHEEL_JVM") sha256 $(sha256sum "$WHEEL_JVM" | cut -c1-16), native $(basename "$WHEEL_NATIVE") sha256 $(sha256sum "$WHEEL_NATIVE" | cut -c1-16), gate ${GATE_C} C, results $O"
NCELL=0
for tier in $TIERS; do
  while IFS='|' read -r t cell a b args; do
    [ "$t" = "$tier" ] || continue
    [ -z "${NS_CELLS:-}" ] || case " $NS_CELLS " in *" $cell "*) ;; *) continue;; esac
    stopped && { END_NOTE="stopped by skip file or abort before cell $cell ($NCELL cells run)"; exit 130; }
    say "$ID: cell $cell start (tier $t: $a vs $b, $args)"
    setsid "$SD/run_study.sh" "$cell" "$a" "$b" $args -n "$ROUNDS" -m "$MAX" -c "$MINC" >> "$LOG" 2>&1 < /dev/null & CP=$!
    while kill -0 "$CP" 2>/dev/null; do
      if stopped; then say "$ID: stop requested: killing cell $cell"; kill -TERM -- "-$CP" 2>/dev/null; sleep 5; kill -KILL -- "-$CP" 2>/dev/null; END_NOTE="stopped by skip file or abort during cell $cell ($NCELL cells complete)"; exit 130; fi
      sleep 10; done
    wait "$CP"; rc=$?; CP=""; NCELL=$((NCELL + 1))
    say "$ID: cell $cell end rc=$rc ($(grep -c . "$O/$cell/ab.txt" 2>/dev/null) lines in $cell/ab.txt)"
  done < <("$SD/plan.sh" list)
done
END_NOTE="all cells of tier(s) $TIERS run ($NCELL cells); per-cell ab.txt under $O"
exit 0
