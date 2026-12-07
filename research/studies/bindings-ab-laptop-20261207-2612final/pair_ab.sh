#!/usr/bin/env bash
# Kit bindings-ab-2612dev2c-laptop-20261207 (ArcadeData/arcadedb-python #353): copied from ../bindings-ab-laptop-20261023 (the release 26.11.1 kit); night_lib.sh is replaced by lib.sh (same function names), tools/ab.py by the kit copy ab.py, env.sh by config.env pins.
# pair_ab.sh COMPARISON ARM_A ARM_B [program args...] [-n ROUNDS] [-m MAX_ROUNDS]: ONE A/B pair on ONE package (PACKAGE=jvm|native), ported 2026-10-30 from ../bindings-ab-20261021/run_ab.sh (night-queue branch only; that folder is untouched).
#   COMPARISON = ingest | udf | callbacks (the program is prog/COMPARISON.py); the program args are its size/shape args (--rows N --shape S ...).
#   Interleaved rounds A,B / B,A / A,B ... (round 0 is warm-up and dropped by ab.py), each run a fresh process (py.sh) pinned with `taskset -c $CPUS` (the lane's two cores from run_ab.sh; default 6,7 only outside it). Every ROUND holds the shared timed lock (night_lib.sh night_take/night_release),
#   night_arm_gate before every run (DECISIONS #214), pkg temperature and throttle ms per run (.meta). Rounds 1..ROUNDS (default 12), then, while fewer than 12 CLEAN pairs remain on the first figure (total|seconds), +1 round up to MAX_ROUNDS (default 20).
#   Resumable: a finished run (non-empty .txt and .meta) is skipped. A run without a RESULT line is announced on stderr with the tail of its log and counted; EMPTY_MAX (3) in a row = exit 4 and an ABORT line in $STATUS_FILE. 75 = deadline (pause).
# Output: $OUT/$PACKAGE/<comparison>-<A>-<B>-<args>/ with A.k.txt B.k.txt *.log *.meta fig-*.jsonl ab.txt (ab.py --noise per figure) and arms.txt. OUT is required (an absolute path).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
C=${1:?comparison}; AA=${2:?armA}; BB=${3:?armB}; shift 3
: "${PACKAGE:?set PACKAGE=jvm|native}"; : "${OUT:?set OUT}";
ARGS=(); N=12; MAX=20; EMPTY=0; EMPTY_MAX=${EMPTY_MAX:-3}; SF=${STATUS_FILE-}
while [ $# -gt 0 ]; do case $1 in -n) N=$2; shift 2;; -m) MAX=$2; shift 2;; *) ARGS+=("$1"); shift;; esac; done
[ "$MAX" -lt "$N" ] && MAX=$N
. "$H/lib.sh"
slug=$(echo "${ARGS[*]}" | tr -c 'A-Za-z0-9\n' '-' | sed 's/--*/-/g;s/^-//;s/-$//'); NAME=$(echo "$C-$AA-$BB-$slug" | tr '+@' 'pb'); O=$OUT/$PACKAGE/$NAME; mkdir -p "$O"
printf 'package %s\ncomparison %s\nA %s\nB %s\nargs %s\n' "$PACKAGE" "$C" "$AA" "$BB" "${ARGS[*]}" > "$O/arms.txt"
PY_CHECK_ONLY=1 "$H/py.sh" > /dev/null || { m="$(date -Is) bindings ABORT: $PACKAGE $NAME: py.sh refuses the package tree (reason above); no run was started"; echo "$m" >&2; [ -n "$SF" ] && echo "$m" >> "$SF"; exit 4; }
CPUS=${CPUS:-6,7}; export CPUS   # kernel list form: the Worker sets HUMEM_HOST_CPUS as "4-5" or "6,7", both are read
cpu_ids() { local P p i; IFS=, read -ra P <<<"$1"; for p in "${P[@]}"; do if [[ $p == *-* ]]; then for ((i = ${p%-*}; i <= ${p#*-}; i++)); do echo "$i"; done; else echo "$p"; fi; done; }
thr() { local t=0 c; for c in $(cpu_ids "$CPUS"); do t=$(( t + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms) )); done; echo "$t"; }
temp() { night_temp_c || echo 0; }
# the noise file is a million lines: smoke and dry runs (KIT_NOGATE=1, never read as a result) skip it
NOISE_ARGS=(--noise "${KIT_NOISE/#\~/$HOME}"); [ "${KIT_NOGATE:-0}" = 1 ] && NOISE_ARGS=()
PYU=(uv run --no-project --quiet --python "$PYV" python -I -B)
# analyse [gate]: ab.py on every figure, or with `gate` only on the deciding one (total | seconds), which is all the top-up loop needs
analyse() { "${PYU[@]}" "$PROG/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl); [ "${1:-}" = gate ] && [ "$f" != fig-total ] && [ "$f" != fig-seconds ] && continue; fl=""; [ "$f" = fig-rows_per_s ] && fl="--higher-is-better"
    { echo "== $f"; "${PYU[@]}" "$H/ab.py" "$j" "${NOISE_ARGS[@]}" $fl 2>&1; } >> "$O/ab.txt"; done; }
clean_pairs() { awk '/^== fig-(total|seconds)$/{on=1;next} /^==/{on=0} on && /^clean pairs/{gsub(",","",$3); print $3; exit}' "$O/ab.txt"; }
one() { local lab=$1 arm=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && [ -s "$f.meta" ] && { night_arm_ref_from_meta "$f.meta"; return 0; }
  night_arm_gate || return 1
  [ "$k" = 0 ] && [ "$lab" = A ] && taskset -c $CPUS "$H/py.sh" "$C.py" --arm "$arm" "${ARGS[@]}" --prepare > /dev/null 2>&1   # cached database of udf (untimed; a no-op for the other programs)
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  taskset -c $CPUS nice -n 0 "$H/py.sh" "$C.py" --arm "$arm" "${ARGS[@]}" > "$f.raw" 2>&1
  grep -a -E "RESULT|CHECK ok|INFO|Error|Exception|assert" "$f.raw" > "$f.txt"; tail -c 100000 "$f.raw" > "$f.log"; rm -f "$f.raw"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -aq '^RESULT' "$f.txt"; then EMPTY=0; echo "$(date +%T) $PACKAGE $NAME $lab=$arm round $k done"
  else EMPTY=$((EMPTY + 1)); echo "$(date +%T) $PACKAGE $NAME $lab=$arm round $k: NO RESULT LINE ($EMPTY in a row, abort at $EMPTY_MAX); last lines of $f.log:" >&2; tail -n 8 "$f.log" >&2
    if [ "$EMPTY" -ge "$EMPTY_MAX" ]; then m="$(date -Is) bindings ABORT: $PACKAGE $NAME: $EMPTY runs in a row produced no RESULT line (first look: $f.log); nothing below this was timed"
      echo "$m" >&2; [ -n "$SF" ] && echo "$m" >> "$SF"; exit 4; fi; fi; }
pair() { local k=$1   # finished rounds cost no lock; a round that cannot finish by DEADLINE + 30 min is dropped whole (exit 75)
  [ -s "$O/A.$k.txt" ] && [ -s "$O/A.$k.meta" ] && [ -s "$O/B.$k.txt" ] && [ -s "$O/B.$k.meta" ] && return 0
  night_take || { echo "$(date +%T) deadline: $PACKAGE $NAME round $k not started"; exit 75; }
  if [ $((k % 2)) = 0 ]; then one A "$AA" $k && one B "$BB" $k; else one B "$BB" $k && one A "$AA" $k; fi || { night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta "$O"/[AB].$k.log; echo "$(date +%T) $PACKAGE $NAME round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release; return 0; }
for k in $(seq 0 "$N"); do pair $k; done
analyse gate; k=$N
while [ "$k" -lt "$MAX" ]; do cp=$(clean_pairs); [ "${cp:-0}" -ge 12 ] && break; k=$((k + 1)); pair $k; analyse gate; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; exit 0
