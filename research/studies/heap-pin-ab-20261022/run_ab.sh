#!/usr/bin/env bash
# REMOVE WHEN: the heap-pin A/B (this folder) is finished and its figure is in the guide.
# run_ab.sh [probe args...]: A = unset (start_jvm(heap_size="4g"), -Xms left to the JVM), B = pin (start_jvm(heap_size="4g", jvm_args=["-Xms4g"])).
# Pattern of ../bindings-ab-20261021/run_ab.sh: ABBA interleaving (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, each run a fresh process
# pinned with `taskset -c 6,7 nice -n 0`, gated by tools/quiet_gate.py 30 900 and the 65 C start gate (waits up to 300 s); sidecar t0/t1/pkg_c/throttle_ms.
# Rounds 0..12 run, then two more rounds at a time (keeps ABBA balance) while ANY figure has fewer than 10 clean pairs, at most round 20.
# Resumable: a finished run (non-empty .txt and .meta) is skipped. WHEEL=<merged-main wheel> required. OUT=<dir> (default ./ab).
# Output: $OUT/A.k.txt B.k.txt *.meta fig-*.jsonl ab.txt (tools/ab.py --noise per figure, lower is better for every figure).
set -u
H=$(cd "$(dirname "$0")" && pwd); AA=unset; BB=pin; ARGS=("$@"); N=12; MAX=20; O=${OUT:-$H/ab}; mkdir -p "$O"
printf 'A %s\nB %s\nargs %s\nwheel %s\n' "$AA" "$BB" "${ARGS[*]}" "${WHEEL:-}" > "$O/arms.txt"
CPUS=6,7; T0=6; T1=7; TOOLS=$H/../../tools
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local lab=$1 arm=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  python3 -I "$TOOLS/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2
  local g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  taskset -c $CPUS nice -n 0 "$H/py.sh" probe.py "$arm" "${ARGS[@]}" 2>&1 | grep -a -E "^(RESULT|CHECK ok|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)" > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $lab=$arm round $k done"; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then one A "$AA" $k; one B "$BB" $k; else one B "$BB" $k; one A "$AA" $k; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
