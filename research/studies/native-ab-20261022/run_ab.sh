#!/usr/bin/env bash
# REMOVE WHEN: the native-ab study (README in this folder) is finished and its figures are in the report.
# run_ab.sh: A = JPype (26.10.2 wheel, Python 3.12), B = native image (pinned in env.sh: PIN). One run = four fresh processes (cold, oltp, sql, graph; run_one.sh).
# Pattern of ../heap-pin-ab-20261022/run_ab.sh: ABBA interleaving (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, cores 6,7, nice 0, tools/quiet_gate.py 30 900 before every process,
# 65 C start gate (thermal_zone7, waits up to 300 s), sidecar t0/t1/pkg_c/throttle_ms. Rounds 0..12, then two more at a time while ANY figure has fewer than 10 clean pairs, at most round 20.
# Resumable: a finished run (non-empty .txt and .meta) is skipped. OUT=<dir> (default ./ab). Ends with `ALLDONE` in the log and the file study-ALLDONE (also on a crash, via trap) that the next queued study waits for.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; AA=A; BB=B; N=12; MAX=20; O=${OUT:-$H/ab}; mkdir -p "$O"; TOOLS=$H/../../tools
trap 'touch "$H/study-ALLDONE"' EXIT
( cd "$PIN" && sha256sum -c SHA256SUMS ) || { echo "pinned library changed: stop"; exit 1; }
printf 'A JPype wheel %s (python %s, JPype1 %s, numpy %s)\nB native image %s (glue %s/glue, isolate args %s)\n' "$WHEEL_JPYPE" "$PYV" "$JP" "$NP" "$PIN/lib/libarcadedb.so" "$PIN" "$ISOLATE_ARGS" > "$O/arms.txt"; cat "$PIN/PIN.txt" >> "$O/arms.txt"
CPUS=6,7; T0=6; T1=7
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local lab=$1 arm=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  local g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  CPUS=$CPUS GATE=1 "$H/run_one.sh" "$arm" > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $lab=$arm round $k done"; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then one A "$AA" $k; one B "$BB" $k; else one B "$BB" $k; one A "$AA" $k; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
