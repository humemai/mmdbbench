#!/usr/bin/env bash
# REMOVE WHEN: the JPype glue A/B (this folder) is finished and its figures are in the guide.
# run_ab.sh [probe args...]: A = main (bindings of origin/main), B = branch (jpype-glue-crossings), both on ONE base wheel (make_arms.py), same probe.py.
# Pattern of ../heap-pin-ab-20261022/run_ab.sh: ABBA interleaving (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, each run a fresh process pinned with
# `taskset -c $CPUS nice -n 0`, gated by tools/quiet_gate.py 30 900 and a package-temperature start gate (waits up to 300 s); sidecar t0/t1/pkg_c/throttle_ms.
# Rounds 0..ROUNDS(12) run, then two more at a time (keeps ABBA balance) while ANY figure has fewer than 10 clean pairs, at most round MAXROUND(20).
# Resumable: a finished run (non-empty .txt and .meta) is skipped. Needs WHEEL_MAIN and WHEEL_BRANCH. OUT=<dir> (default ./ab).
# Machine settings (defaults = the laptop): CPUS=6,7 (two CPUs of the lane; their throttle counters are summed), ZONE=<index of the x86_pkg_temp thermal zone> (found by type when unset), GATE_C=65,
# NOISE=~/build-scratch/laptop_noise.jsonl (the noise sampler's file, for ab.py --noise), PY=3.14 (python tag of the wheels), ENVSH (sourced by py.sh), TOOLS=<dir of ab.py, quiet_gate.py>.
# Output: $OUT/A.k.txt B.k.txt *.meta fig-*.jsonl ab.txt (tools/ab.py --noise per figure, lower is better for every figure; ratio B/A below 1 = the branch is faster).
set -u
H=$(cd "$(dirname "$0")" && pwd); AA=main; BB=branch; ARGS=("$@"); N=${ROUNDS:-12}; MAX=${MAXROUND:-20}; O=${OUT:-$H/ab}; mkdir -p "$O"; EMPTY=0; EMPTY_MAX=${EMPTY_MAX:-3}
NIGHT=0; if [ -n "${NIGHT_LIB:-}" ]; then . "$NIGHT_LIB"; NIGHT=1; fi   # 2026-10-23: laptop night queue (NIGHT_LIB set by *-laptop-2026* wrappers): shared timed lock per ROUND, night_gate before every run, deadline -> exit 75; unset = unchanged
: "${WHEEL_MAIN:?set WHEEL_MAIN}"; : "${WHEEL_BRANCH:?set WHEEL_BRANCH}"; export WHEEL_MAIN WHEEL_BRANCH
printf 'A %s\nB %s\nargs %s\nwheel_main %s\nwheel_branch %s\ncpus %s\n' "$AA" "$BB" "${ARGS[*]}" "$WHEEL_MAIN" "$WHEEL_BRANCH" "${CPUS:-6,7}" > "$O/arms.txt"
CPUS=${CPUS:-6,7}; T0=${CPUS%%,*}; T1=${CPUS##*,}; ZONE=${ZONE:-$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type")" = x86_pkg_temp ] && echo "${z##*thermal_zone}"; done | head -1)}; GATE_C=${GATE_C:-65}; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}; TOOLS=${TOOLS:-$H/../../tools}
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone$ZONE/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local lab=$1 arm=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$NIGHT" = 1 ]; then night_gate || return 1; else
  python3 -I "$TOOLS/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2
  local g0=$SECONDS; while [ "$(temp)" -gt "$GATE_C" ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  fi
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  taskset -c $CPUS nice -n 0 "$H/py.sh" probe.py "$arm" "${ARGS[@]}" 2>&1 | grep -a -E "^(RESULT|CHECK ok|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)" > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  # 2026-10-23 empty-run guard: a run without a RESULT line is not a result (removed, so a resume retries it); EMPTY_MAX in a row end the script with exit 4
  if grep -aq '^RESULT' "$f.txt"; then EMPTY=0; echo "$(date +%T) $lab=$arm round $k done"
  else EMPTY=$((EMPTY + 1)); echo "$(date +%T) $lab=$arm round $k: NO RESULT LINE ($EMPTY in a row, abort at $EMPTY_MAX); last lines:" >&2; tail -n 8 "$f.txt" >&2; mv -f "$f.txt" "$f.noresult.$EMPTY" 2>/dev/null; rm -f "$f.meta"
    [ "$EMPTY" -ge "$EMPTY_MAX" ] && { echo "$(date -Is) jpype-glue ABORT: $EMPTY runs in a row produced no RESULT line (see $O/*.noresult.*); nothing below this was timed" >&2; exit 4; }; fi; return 0; }
pair() { local k=$1
  if [ "$NIGHT" = 1 ]; then   # night queue: finished rounds cost no lock; the round holds the timed lock; a round that cannot finish by DEADLINE + 30 min is dropped whole (exit 75)
    [ -s "$O/A.$k.txt" ] && [ -s "$O/A.$k.meta" ] && [ -s "$O/B.$k.txt" ] && [ -s "$O/B.$k.meta" ] && return 0
    night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
    if [ $((k % 2)) = 0 ]; then one A "$AA" $k && one B "$BB" $k; else one B "$BB" $k && one A "$AA" $k; fi || { night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    night_release; return 0
  fi
  if [ $((k % 2)) = 0 ]; then one A "$AA" $k; one B "$BB" $k; else one B "$BB" $k; one A "$AA" $k; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
