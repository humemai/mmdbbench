#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study (README in this folder) is finished and its figure is in the report.
# run_ab.sh: three arms A = no AOT cache, B1 = AOT cache trained on the broad workload, B2 = cache trained on the tiny (cold-start) workload; all on the merged-main wheel (env.sh). Caches are (re)created first
# by mkcache.sh (cores 6,7, untimed, creation wall time kept in $CACHE_DIR/creation.txt). One run = one fresh process (cold start to first query, then 300k insert / 3,000 lookups / 20 scans in the same process).
# Order per round: even A,B1,B2; odd B2,B1,A. Round 0 dropped by ab.py; cores 6,7, nice 0, quiet gate 30 900 and the 65 C gate (thermal_zone7, 300 s cap) before each run; sidecar t0/t1/pkg_c/throttle_ms.
# Rounds 0..12 then two more at a time while ANY figure has fewer than 10 clean pairs, at most round 20. Resumable. OUT=<dir> default ./ab. Ends with ALLDONE in the log and the file study-ALLDONE (also on a crash).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; N=12; MAX=20; O=${OUT:-$H/ab}; mkdir -p "$O"; TOOLS=$H/../../tools; CPUS=6,7; T0=6; T1=7
trap 'touch "$H/study-ALLDONE"' EXIT
CPUS=$CPUS "$H/mkcache.sh" || { echo "cache creation or verification failed: stop"; exit 1; }
{ echo "wheel $WHEEL (python $PYV)"; cat "$CACHE_DIR/creation.txt"; ls -l "$CACHE_DIR"/*.aot; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  python3 -I "$TOOLS/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2
  local g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  CPUS=$CPUS "$H/run_one.sh" "$arm" > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then one A $k; one B1 $k; one B2 $k; else one B2 $k; one B1 $k; one A $k; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
