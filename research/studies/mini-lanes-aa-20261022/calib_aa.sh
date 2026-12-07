#!/usr/bin/env bash
# REMOVE WHEN: the mini lanes A/A result is read and its verdict is in DECISIONS.md (README.md here).
# calib_aa.sh: mini lanes A/A calibration (2026-10-22). Runs on mini from ~/ab-2610/repros/mini-lanes-aa-20261022/, started detached by launch.sh.
# Phases: wait for qMA02 to end -> alone gate -> noise sampler -> preflight (warm-up + sizing, untimed) -> C1 (one lane, cool-down gate on) -> T3 (three lanes at once, gate off).
# It owns conf/hold-calib-aa (content = its PID): stage_lib.sh's prelude() holds the next stage (qMA03) while that file exists and the PID lives.
# The EXIT trap scores the run, removes the hold and writes $RES/DONE, so qMA03 starts even if this script fails or is killed. Kills only the PIDs it started.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ID=calibAA
. "$HOME/ab-2610/lib/stage_lib.sh"      # AB, NOISE, GATE_C, GATE_CAP_S, say, wait_alone, start_sampler, stop_sampler, guard
AB_HELPERS=16-19                         # NOT the stage's 12-15: lane 3 runs on E cores 12,13 (sampler and this shell stay off every lane)
RES=$AB/out/mini-lanes-aa-20261022; HOLD=$AB/conf/hold-calib-aa
mkdir -p "$RES/sync" "$AB/scratch/aa-work"; LOG=$RES/driver.log
ROWS=200000; VECS=50000; QUERIES=500; ROUNDS=12        # rounds 0..ROUNDS, round 0 = warm-up (ab.py drops it): 12 ABBA rounds per lane, as scored
LANE_C1=2,4; LANE_L1=2,4; LANE_L2=6,8; LANE_L3=12,13
PIDS=()
t() { date +%s.%N; }
echo $$ > "$HOLD.tmp" && mv -f "$HOLD.tmp" "$HOLD"; echo $$ > "$RES/driver.pid"
finish() {
  local rc=$?; trap - EXIT
  touch "$RES/sync/abort"
  for p in "${PIDS[@]:-}"; do [ -n "$p" ] && { pkill -TERM -P "$p" 2>/dev/null; kill "$p" 2>/dev/null; }; done   # only what this script started
  stop_sampler
  if [ -s "$RES/t_start" ]; then
    python3 -I -c 'import sys,json; t0=float(open(sys.argv[2]).read())-60
for l in open(sys.argv[1]):
    try:
        if json.loads(l)["ts"]>=t0: print(l,end="")
    except Exception: pass' "$NOISE" "$RES/t_start" > "$RES/noise-slice.jsonl" 2>/dev/null
    python3 -I "$HERE/score.py" "$RES" --ab "$AB/tools/ab.py" --noise "$RES/noise-slice.jsonl" > "$RES/score-on-mini.txt" 2>&1 || true
  fi
  rm -f "$HOLD"
  echo "rc=$rc $(date -Is)" > "$RES/DONE"
  say "$ID finished rc=$rc: $RES/DONE written, conf/hold-calib-aa removed (qMA03 may start)"
}
trap finish EXIT

[ -e "$AB/conf/skip-calib-aa" ] && { say "$ID SKIP: conf/skip-calib-aa exists"; exit 0; }
say "$ID: queued behind qMA02 (holds qMA03 until it ends; PID $$)"
while ! grep -qx "qMA02 ALL-DONE" "$S" 2>/dev/null && ! grep -q "] STOPPED qMA02 by hand" "$S" 2>/dev/null; do sleep 20; done
[ -e "$AB/conf/skip-calib-aa" ] && { say "$ID SKIP: conf/skip-calib-aa exists"; exit 0; }
wait_alone || exit 1                      # as every stage: no foreign container, 1-min load < 1.0 (the cool-down from qMA02's last run)
start_sampler; guard & GUARD=$!           # noise samples for every run window (ab.py --noise drops runs no sample covers)
date +%s.%N > "$RES/t_start"
{ echo "start $(date -Is)"; uname -r; grep -m1 'model name' /proc/cpuinfo
  echo "governor cpu2 $(cat /sys/devices/system/cpu/cpu2/cpufreq/scaling_governor 2>/dev/null) cpu12 $(cat /sys/devices/system/cpu/cpu12/cpufreq/scaling_governor 2>/dev/null) no_turbo $(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)"
  echo "wheel $(cat "$AB/conf/wheel-26.10.2")  GATE_C $GATE_C GATE_CAP_S $GATE_CAP_S  lanes C1 $LANE_C1 | T3 $LANE_L1 / $LANE_L2 / $LANE_L3  helpers $AB_HELPERS"; } > "$RES/env.txt"
say "$ID START: mini lanes A/A (C1 on $LANE_C1 with gate ${GATE_C} C, then T3 on $LANE_L1 / $LANE_L2 / $LANE_L3 without gate; helpers $AB_HELPERS; results $RES)"
WHEEL=$(cat "$AB/conf/wheel-26.10.2"); export WHEEL

TEMPZ=; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type")" = x86_pkg_temp ] && TEMPZ=$z; done
temp() { echo $(( $(cat "$TEMPZ/temp") / 1000 )); }
thr() { local s=0 c; for c in ${1//,/ }; do s=$(( s + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms) )); done; echo $s; }

# ---- preflight (untimed): (1) tiny warm-up run on the helper cores with network: fills the uv cache; then everything is UV_OFFLINE. (2) one full-size run on 2,4; if its
# process wall (uv start + JVM + data + checks) is outside 45-90 s the sizes are scaled once (target 65 s, factor 0.25-4) and then fixed for C1 and T3 and both arms. Written to sizes.env.
preflight() {
  say "$ID: preflight warm-up (uv cache) and sizing run"
  mkdir -p "$RES/pre"; export BENCH_WORK=$AB/scratch/aa-work/pre BENCH_HEAP=2g
  taskset -c "$AB_HELPERS" "$HERE/py.sh" aa_mix.py --arm W --rows 20000 --vecs 3000 --queries 20 > "$RES/pre/warm.txt" 2>&1
  grep -q '^CHECK ok' "$RES/pre/warm.txt" || { say "$ID ABORT: warm-up run failed, see $RES/pre/warm.txt"; return 1; }
  export UV_OFFLINE=1
  local s0 s1 tot; s0=$(t)
  taskset -c "$LANE_C1" "$HERE/py.sh" aa_mix.py --arm S --rows $ROWS --vecs $VECS --queries $QUERIES 2>&1 | grep -a -E '^(RESULT|CHECK ok|INFO arm)|Traceback|Error|Exception' > "$RES/pre/size.txt"
  s1=$(t)
  grep -q '^CHECK ok' "$RES/pre/size.txt" || { say "$ID ABORT: sizing run failed, see $RES/pre/size.txt"; return 1; }
  tot=$(python3 -I -c 'import sys; print(round(float(sys.argv[2]) - float(sys.argv[1]), 1))' "$s0" "$s1")
  read -r ROWS VECS < <(python3 -I - "$tot" "$ROWS" "$VECS" <<'PY'
import sys
t, r, v = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
f = 1.0 if 45 <= t <= 90 else min(4.0, max(0.25, 65.0 / t))
print(max(10000, int(round(r * f / 10000.0)) * 10000), max(1000, int(round(v * f ** 0.6 / 1000.0)) * 1000))   # the index build dominates and grows faster than linear: vectors scale with f**0.6
PY
)
  echo "ROWS=$ROWS VECS=$VECS QUERIES=$QUERIES sizing_wall_s=$tot" > "$RES/sizes.env"; say "$ID: sizes rows $ROWS vecs $VECS (sizing run wall $tot s)"
}
preflight || exit 1

# ---- one run: one(DIR CPUS LABEL K GATE) -> DIR/LABEL.K.txt (stdout lines) and DIR/LABEL.K.meta (t0 t1 pkg_c throttle_ms ...). Same sidecar as the bindings study's run_ab.sh.
# LANE (set per lane subshell) names the scratch dir. quiet gate as the stages; GATE=1: wait for GATE_C (cap GATE_CAP_S), GATE=0: no cool-down wait at all.
one() {
  local dir=$1 cpus=$2 lab=$3 k=$4 gate=$5 f=$1/$3.$4 gw=0 g0=$SECONDS
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  [ -e "$RES/sync/abort" ] && return 1
  mkdir -p "$dir"
  python3 -I "$AB/tools/quiet_gate.py" 30 900 || echo "$(date +%T) $LANE quiet gate timed out" >> "$LOG"
  if [ "$gate" = 1 ]; then while [ "$(temp)" -gt "$GATE_C" ] && [ $((SECONDS - g0)) -lt "$GATE_CAP_S" ]; do sleep 5; done; fi
  gw=$((SECONDS - g0))
  local t0 p0 m0; t0=$(t); p0=$(temp); m0=$(thr "$cpus")
  BENCH_WORK=$AB/scratch/aa-work/$LANE BENCH_HEAP=2g taskset -c "$cpus" nice -n 0 "$HERE/py.sh" aa_mix.py --arm "$lab" --rows $ROWS --vecs $VECS --queries $QUERIES 2>&1 \
    | grep -a -E '^(RESULT|CHECK ok|INFO arm)|Traceback|Error|Exception' > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(t), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr "$cpus") - m0 )), \"cpus\": \"$cpus\", \"gate\": $gate, \"gate_wait_s\": $gw}" > "$f.meta"
  echo "$(date +%T) $LANE $lab round $k done (pkg_c at start $p0, $(grep -a -m1 'RESULT total' "$f.txt" | cut -d' ' -f3) s)" >> "$LOG"
}
pair() { local dir=$1 cpus=$2 k=$3 gate=$4; if [ $((k % 2)) = 0 ]; then one "$dir" "$cpus" A "$k" "$gate"; one "$dir" "$cpus" B "$k" "$gate"; else one "$dir" "$cpus" B "$k" "$gate"; one "$dir" "$cpus" A "$k" "$gate"; fi; }

# ---- emergency valve only: the CPU throttles itself near 100 C; if the package stays at 104 C or more for 15 s, all lanes stop (sync/abort) and the stage hands on.
watch_temp() { local n=0; while sleep 5; do [ "$(temp)" -ge 104 ] && n=$((n + 1)) || n=0; [ "$n" -ge 3 ] && { touch "$RES/sync/abort"; say "$ID ABORT: package at 104 C or more for 15 s"; return; }; done; }
watch_temp & PIDS+=($!)

# ---- C1: one lane on 2,4, cool-down gate on, as today.
. "$RES/sizes.env"; echo "$(t)" > "$RES/c1.t_start"; say "$ID: C1 start"
( LANE=c1; for k in $(seq 0 $ROUNDS); do pair "$RES/c1" "$LANE_C1" "$k" 1; done )
echo "$(t)" > "$RES/c1.t_end"; say "$ID: C1 end"

# ---- T3: three lanes at once, gate off. Start barrier; each lane runs its 13 rounds back to back, then PAD runs (not scored) until all three are done, so the
# neighbours are busy for the whole of every scored run. score.py reports the overlap per run.
lane_t3() {
  local name=$1 cpus=$2 dir=$RES/$1 w0=$SECONDS n=0; LANE=$name; mkdir -p "$dir/pad"
  touch "$RES/sync/ready-$name"
  while [ "$(ls "$RES/sync" | grep -c '^ready-')" -lt 3 ] && [ $((SECONDS - w0)) -lt 300 ]; do sleep 0.2; done
  for k in $(seq 0 $ROUNDS); do pair "$dir" "$cpus" "$k" 0; done
  t > "$RES/sync/done-$name"
  while [ "$(ls "$RES/sync" | grep -c '^done-')" -lt 3 ] && [ $n -lt 80 ] && [ ! -e "$RES/sync/abort" ]; do n=$((n + 1)); one "$dir/pad" "$cpus" PAD "$n" 0; done
}
echo "$(t)" > "$RES/t3.t_start"; say "$ID: T3 start (three lanes)"
lanes=(); ( lane_t3 t3-l1 "$LANE_L1" ) & lanes+=($!); ( lane_t3 t3-l2 "$LANE_L2" ) & lanes+=($!); ( lane_t3 t3-l3 "$LANE_L3" ) & lanes+=($!)
PIDS+=("${lanes[@]}")
wait "${lanes[@]}"
echo "$(t)" > "$RES/t3.t_end"; say "$ID: T3 end"
exit 0
