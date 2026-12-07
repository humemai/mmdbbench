#!/usr/bin/env bash
# REMOVE WHEN: the native-ab-laptop study (README in this folder) is finished and its figures are in the report.
# run_ab.sh: A = JVM wheel 26.10.2 over JPype, B = arcadedb-embedded-native preview wheel (env.sh). One run = four fresh processes (cold, oltp, sql, graph; run_one.sh). Same protocol as ../native-ab-20261022/run_ab.sh
# (the mini and first laptop version): ABBA (even rounds A,B; odd B,A), round 0 dropped by ab.py, cores 6,7, nice 0, 12 rounds then +2 until every figure has >= 10 clean pairs, at most MAXR (default 20).
# Changes for the night queue: each ROUND holds the shared timed lock (night_lib.sh: night_take/night_release, shared with the 03:00 nightly), gates are night_gate (deadline-aware), a round that would start after
# $NIGHT_DEADLINE is not started, a round that cannot finish by DEADLINE + 30 min is deleted whole, and the script then exits 75 (the queue resumes it next night: finished runs are skipped).
# Exit 0 = ALLDONE (ab.txt final), 75 = paused at the deadline, 1 = refused (wheel hash changed). OUT=<dir> (default ./ab), MAXR=<n>, NROUNDS=<n> (default 12; dry runs only).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-20}; O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}
( cd "$H" && sha256sum -c SHA256SUMS ) || { echo "pinned wheel changed: stop"; exit 1; }
printf 'A JVM wheel %s (python %s, JPype1 %s, numpy %s)\nB native preview wheel %s (isolate args %s, alias %s)\ncpus %s; %s; %s\n' "$WHEEL_JVM" "$PYV" "$JP" "$NP" "$WHEEL_NATIVE" "$ISOLATE_ARGS" "$ALIAS" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$O/arms.txt"; cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  local t0 p0 m0 rc; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  CPUS=$CPUS "$H/run_one.sh" "$arm" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1; night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  if [ $((k % 2)) = 0 ]; then one A $k && one B $k; else one B $k && one A $k; fi || { night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
