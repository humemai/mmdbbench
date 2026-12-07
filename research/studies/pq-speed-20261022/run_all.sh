#!/usr/bin/env bash
# SUPERSEDED 2026-10-22 on mini by two lane jobs (mini_driver_in.sh on lane 3, mini_driver_out.sh on lane 2, queued by ~/ab-2610/lanes/lane_queue.sh; README 'Lane port'). This three-lane script (wait_alone, all lanes at once) is kept only for reference; do not start it on mini.
# run_all.sh: the whole study on mini (started detached by launch.sh). Phases, each resumable (marker files in $RES/phase/):
#   P1 prep (queries, ground truth, three builds in parallel on the three lanes' CPUs)  P2 calib IN  P3 captune (OUT cap)  P4 calib OUT  P5 lanes  P6 score
# Lanes (CPUs from the mini lanes plan, pending its A/A calibration): L1 2,4 = IN regime, both targets; L2 6,8 = OUT regime, both targets (the ONLY lane that reads the disk heavily);
# L3 E cores 12,13 = IN regime replicate on the other core type (pairs never cross lanes). Helpers (copy, sampler, this shell) on 16-19. Only mab-* containers (stage_lib's wait_alone ignores them).
# Env: ROUNDS (default 12 scored rounds + round 0), WAIT_FOR_FILE (start only after this file exists, e.g. the A/A calibration DONE), GATE (default 0 for parallel lanes).
set -u
H=$(cd "$(dirname "$0")" && pwd); ID=pqSpeed
. "$HOME/ab-2610/lib/stage_lib.sh"; . "$H/env.sh"
AB_HELPERS=16-19; HELPERS=16-19; ROUNDS=${ROUNDS:-12}; mkdir -p "$RES/phase" "$SC"; LOG=$RES/driver.log; PIDS=()
finish() { local rc=$?; trap - EXIT; for p in "${PIDS[@]:-}"; do [ -n "$p" ] && { pkill -TERM -P "$p" 2>/dev/null; kill "$p" 2>/dev/null; }; done; stop_sampler
  docker ps --format '{{.Names}}' | grep '^mab-pqs-' | xargs -r docker stop >/dev/null 2>&1   # only our own containers
  echo "rc=$rc $(date -Is)" > "$RES/DONE"; say "$ID finished rc=$rc: $RES/DONE"; }
trap finish EXIT
phase() { local n=$1; shift; [ -e "$RES/phase/$n" ] && return 0; say "$ID: $n start"; "$@" >> "$LOG" 2>&1 || { say "$ID ABORT in $n, see $LOG"; exit 1; }; touch "$RES/phase/$n"; say "$ID: $n end"; }
[ -n "${WAIT_FOR_FILE:-}" ] && while [ ! -e "$WAIT_FOR_FILE" ]; do sleep 30; done
wait_alone || exit 1
start_sampler; guard & GUARD=$!; date +%s.%N > "$RES/t_start"
{ echo "start $(date -Is)"; uname -r; grep -m1 'model name' /proc/cpuinfo; echo "wheel $WHEEL N $N NQ $NQ WARM $WARM ARMS $ARMS ROUNDS $ROUNDS IN $IN_CAP/$IN_HEAP OUT heap $OUT_HEAP"; docker --version; } > "$RES/env.txt"
phase P1-prep "$H/prep.sh" 2,4 6,8 12,13
phase P2-calib-IN "$H/calib.sh" IN 2,4
phase P3-captune "$H/captune.sh" 6,8
. "$RES/caps.env"; . "$RES/fused-gate.env"
phase P4-calib-OUT "$H/calib.sh" OUT 6,8
say "$ID: lanes start (OUT status $OUT_STATUS, cap $OUT_CAP, fusedPQ gate $FUSED_GATE)"
( "$H/lane.sh" IN 2,4 "0.95 0.99" "$ROUNDS" L1 >> "$LOG" 2>&1 ) & PIDS+=($!)
( "$H/lane.sh" OUT 6,8 "0.95 0.99" "$ROUNDS" L2 >> "$LOG" 2>&1 ) & PIDS+=($!)
( HELPERS=16-19 "$H/lane.sh" IN 12,13 "0.95 0.99" "$ROUNDS" L3 >> "$LOG" 2>&1 ) & PIDS+=($!)
wait "${PIDS[@]}"
python3 -I -c 'import sys,json; t0=float(open(sys.argv[2]).read())-60
for l in open(sys.argv[1]):
    try:
        if json.loads(l)["ts"]>=t0: print(l,end="")
    except Exception: pass' "$NOISE" "$RES/t_start" > "$RES/noise-slice.jsonl" 2>/dev/null
python3 -I "$H/score.py" "$RES" --ab "$AB/tools/ab.py" --noise "$RES/noise-slice.jsonl" > "$RES/score-on-mini.txt" 2>&1
exit 0
