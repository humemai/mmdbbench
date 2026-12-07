#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# run_ab.sh COMPARISON ARM_A ARM_B [program args...] [-n ROUNDS] [-m MAX_ROUNDS]
#   COMPARISON = ingest | materialize | udf | callbacks | loadpath | vectors (the program is COMPARISON.py); the program args are its size/shape args (--rows N --shape S ...).
#   Interleaved rounds A,B / B,A / A,B ... (round 0 is warm-up and dropped by ab.py), each run a fresh process: `uv run ... python prog.py --arm X ...`
#   pinned with `taskset -c 6,7 nice -n 0`, no docker (WHEEL=<wheel> for the merged wheel; OVERLAY=<dir> only for untimed smoke). Per run a sidecar like ab_gav.sh:
#   t0, t1, package temperature at start (x86_pkg_temp, thermal_zone7), throttle ms summed over the pinned cores, and the 65 C start gate (waits up to 300 s).
#   ROUNDS (default 12): rounds 1..ROUNDS are run, then, while fewer than 12 CLEAN pairs remain on the first figure (ab.py's count after the noise filter and the
#   throttle/temperature rules) rounds are added one at a time up to MAX_ROUNDS (default 20). Resumable: a finished run (non-empty .txt and .meta) is skipped.
#   DRY_TIMING=1: no gate, pinned to cores 4,5, throttle read from them: proves the path end to end, the numbers are not timings.
# 2026-10-23 guard (the qMA05 incident: 135 pairs of empty runs, the installer error was grepped away): the raw output of every run is kept as <label>.<k>.log (last 100 kB),
#   a run without a RESULT line is announced on stderr with the last lines of its log and counted; EMPTY_MAX (default 3) such runs in a row end this script with exit 4 and one ABORT line in
#   $STATUS_FILE (if set); plan.sh then stops too. A good run resets the count. Exit 0 = all pairs done, 4 = runs produce no result.
# Output: ab/<comparison>-<A>-<B>-<args>/ with A.k.txt B.k.txt *.meta fig-*.jsonl ab.txt (ab.py --noise per figure) and arms.txt.
set -u
H=$(cd "$(dirname "$0")" && pwd); C=${1:?comparison}; AA=${2:?armA}; BB=${3:?armB}; shift 3
ARGS=(); N=12; MAX=20; EMPTY=0; EMPTY_MAX=${EMPTY_MAX:-3}; SF=${STATUS_FILE-}
while [ $# -gt 0 ]; do case $1 in -n) N=$2; shift 2;; -m) MAX=$2; shift 2;; *) ARGS+=("$1"); shift;; esac; done
[ "$MAX" -lt "$N" ] && MAX=$N
NIGHT=0; if [ -n "${NIGHT_LIB:-}" ]; then . "$NIGHT_LIB"; NIGHT=1; fi   # 2026-10-23: laptop night queue (NIGHT_LIB set by *-laptop-2026* wrappers): shared timed lock per ROUND, night_gate before every run, deadline -> exit 75; unset = unchanged
slug=$(echo "${ARGS[*]}" | tr -c 'A-Za-z0-9\n' '-' | sed 's/--*/-/g;s/^-//;s/-$//'); NAME=$(echo "$C-$AA-$BB-$slug" | tr '+@' 'pb'); O=${OUT:-$H/ab}/$NAME; mkdir -p "$O"
printf 'comparison %s\nA %s\nB %s\nargs %s\nengine %s\n' "$C" "$AA" "$BB" "${ARGS[*]}" "${ENGINE:-}" > "$O/arms.txt"
PY_CHECK_ONLY=1 "$H/py.sh" > /dev/null || { m="$(date -Is) bindings ABORT: $NAME: py.sh refuses the wheel/overlay (reason above); no run was started"; echo "$m" >&2; [ -n "$SF" ] && echo "$m" >> "$SF"; exit 4; }
if [ "${DRY_TIMING:-0}" = 1 ]; then CPUS=${CPUS:-4,5}; else CPUS=${CPUS:-6,7}; fi; T0=${CPUS%,*}; T1=${CPUS#*,}
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { if [ "$NIGHT" = 1 ]; then night_temp_c || echo 0; else echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); fi; }   # night queue: by thermal-zone TYPE (night_lib.sh)
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl); fl=""; { [ "$f" = fig-rows_per_s ] || [ "$f" = fig-recall_at_10 ]; } && fl="--higher-is-better"
    { echo "== $f"; python3 "$H/../../tools/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl $fl 2>&1; } >> "$O/ab.txt"; done; }
clean_pairs() { awk '/^== fig-(total|seconds)$/{on=1;next} /^==/{on=0} on && /^clean pairs/{gsub(",","",$3); print $3; exit}' "$O/ab.txt"; }
one() { local lab=$1 arm=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && [ -s "$f.meta" ] && { [ "$NIGHT" = 1 ] && night_arm_ref_from_meta "$f.meta"; return 0; }
  if [ "$NIGHT" = 1 ]; then night_arm_gate || return 1; else   # 2026-10-25 (DECISIONS #214): gate + second arm within 2 C of the first arm's start temperature (night_lib.sh)
  python3 -I "$H/../../tools/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2  # 2026-10-21
  if [ "${DRY_TIMING:-0}" != 1 ]; then local g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done; fi
  fi
  [ "$k" = 0 ] && [ "$lab" = A ] && taskset -c $CPUS "$H/py.sh" "$C.py" --arm "$arm" "${ARGS[@]}" --prepare > /dev/null 2>&1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  taskset -c $CPUS nice -n 0 "$H/py.sh" "$C.py" --arm "$arm" "${ARGS[@]}" > "$f.raw" 2>&1
  grep -a -E "RESULT|CHECK ok|INFO|Error|Exception|assert" "$f.raw" > "$f.txt"; tail -c 100000 "$f.raw" > "$f.log"; rm -f "$f.raw"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -aq '^RESULT' "$f.txt"; then EMPTY=0; echo "$(date +%T) $NAME $lab=$arm round $k done"
  else EMPTY=$((EMPTY + 1)); echo "$(date +%T) $NAME $lab=$arm round $k: NO RESULT LINE ($EMPTY in a row, abort at $EMPTY_MAX); last lines of $f.log:" >&2; tail -n 8 "$f.log" >&2
    if [ "$EMPTY" -ge "$EMPTY_MAX" ]; then m="$(date -Is) bindings ABORT: $NAME: $EMPTY runs in a row produced no RESULT line (first look: $f.log); nothing below this was timed"
      echo "$m" >&2; [ -n "$SF" ] && echo "$m" >> "$SF"; exit 4; fi; fi; }
pair() { local k=$1
  if [ "$NIGHT" = 1 ]; then   # night queue: finished rounds cost no lock; the round holds the timed lock; a round that cannot finish by DEADLINE + 30 min is dropped whole (exit 75)
    [ -s "$O/A.$k.txt" ] && [ -s "$O/A.$k.meta" ] && [ -s "$O/B.$k.txt" ] && [ -s "$O/B.$k.meta" ] && return 0
    night_take || { echo "$(date +%T) deadline: $NAME round $k not started"; exit 75; }
    if [ $((k % 2)) = 0 ]; then one A "$AA" $k && one B "$BB" $k; else one B "$BB" $k && one A "$AA" $k; fi || { night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta "$O"/[AB].$k.log; echo "$(date +%T) $NAME round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    night_release; return 0
  fi
  if [ $((k % 2)) = 0 ]; then one A "$AA" $k; one B "$BB" $k; else one B "$BB" $k; one A "$AA" $k; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do cp=$(clean_pairs); [ "${cp:-0}" -ge 12 ] && break; k=$((k + 1)); pair $k; analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; exit 0
