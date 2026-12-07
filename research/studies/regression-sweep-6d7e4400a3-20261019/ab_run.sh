#!/usr/bin/env bash
# ab_run.sh MODE NAME JDK N CMD...: interleaved A/B timing run, old build (O = a77e4fef37 jars) against new build (N = 6d7e4400a3 jars).
# Runs k = 0..N; run 0 of each arm is the warm-up (ab_stats.py discards it); the order inside each pair alternates (new,old then old,new ...).
# Output ab/NAME-jdkJDK/{old,new}.K.txt (stdout of the run; header lines start with '#').
#   MODE run1:   CMD = JAVAFILE [program args...], run through run1.sh (cores 6-7, container cap MEM); the caller exports MEM XMX TMO JVMFLAGS TZUTC NODB CLIB as the sweep's list line had them.
#   MODE runner: CMD = a runner script and its args, with @IMG@ replaced by the arm's image (the runner's own args name cores 6-7).
# One JVM at a time; MemAvailable minus the container cap (MEM, default 4g; the runner mode uses the runner's own 4g) must stay >= 8 GiB (waits up to an hour).
set -u
S=$(cd "$(dirname "$0")" && pwd)
MODE=$1; NAME=$2; JDK=$3; N=$4; shift 4
OLDLIB=${OLDLIB:-$HOME/build-scratch/jars-a77e4fef37/arcadedb-lib}; NEWLIB=${NEWLIB:-$HOME/build-scratch/jars-6d7e4400a3/arcadedb-lib}  # env override: used for the bisect of the MinMaxSql signal
OLDIMG=${OLDIMG:-arcadedb-snap:sweep-a77e4fef37-ci}; NEWIMG=arcadedb-snap:sweep-6d7e4400a3-ci
O=$S/ab/$NAME-jdk$JDK; mkdir -p "$O"
CAP=${MEM:-4g}; CAP=${CAP%g}
gate() { local a; for i in $(seq 1 ${GATE_MIN:-60}); do a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((a - CAP)) -ge 8 ] && return 0; sleep 60; done; return 1; }
# 2026-10-09: per run a sidecar $f.meta (t0, t1 UTC epoch, pkg_c at start, core_throttle_count delta on cores 6-7) for tools/ab.py via ab_jsonl.py
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu6/thermal_throttle/core_throttle_count) + $(cat /sys/devices/system/cpu/cpu7/thermal_throttle/core_throttle_count) )); }
thrms() { echo $(( $(cat /sys/devices/system/cpu/cpu6/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu7/thermal_throttle/core_throttle_total_time_ms) )); }
wait_foreign() { while [ -e "$HOME/build-scratch/.laptop-quiet" ] || python3 -I "$S/foreign_cores.py" 6-7 >/dev/null; do sleep 60; done; }  # 2026-10-11: another AI session may hold cores 6-7 or have set the quiet flag
one() { # one ARM K
  local arm=$1 k=$2 lib img f=$O/$1.$2
  [ -s "$f.txt" ] && return 0
  if [ "$arm" = old ]; then lib=$OLDLIB; img=$OLDIMG; else lib=$NEWLIB; img=$NEWIMG; fi
  wait_foreign
  gate || { echo "gate timeout" > "$f.txt"; return 1; }
  # 2026-10-10: thermal gate GATE_C (default 65): wait (5 s polls, 300 s cap) until x86_pkg_temp is at or below it before the run starts
  local g0=$SECONDS; while [ $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )) -gt "${GATE_C:-65}" ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  local t0 p0 th0 th1; t0=$(date +%s.%N); p0=$(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); th0=$(thr); TMS0=$(thrms)
  if [ "$MODE" = run1 ]; then
    CORES=6-7 NICE=0 "${RUN1:-$S/run1.sh}" "$CMD1" "$lib" "$JDK" "$f" "${CMDR[@]}"
  else
    local args=() a
    for a in "${CMDR_ALL[@]}"; do args+=("${a//@IMG@/$img}"); done
    { echo "# cmd: ${args[*]}"; "${args[@]}"; echo "# exit $?"; } > "$f.txt" 2>&1
  fi
  th1=$(thr); echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle\": $((th1 - th0)), \"throttle_ms\": $(( $(thrms) - TMS0 ))}" > "$f.meta"
  "$S/cleanup_sweep.sh" >/dev/null
  echo "$(date +%T) $NAME $arm $k jdk$JDK done"
}
CMD1=${1:-}; CMDR=("${@:2}"); CMDR_ALL=("$@")
for k in $(seq 0 "$N"); do
  if [ $((k % 2)) = 0 ]; then one new $k; one old $k; else one old $k; one new $k; fi
done
echo AB-DONE "$NAME" jdk"$JDK"
