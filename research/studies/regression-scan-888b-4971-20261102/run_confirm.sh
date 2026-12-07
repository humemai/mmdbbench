#!/usr/bin/env bash
# REMOVE WHEN: the scan's regressions are filed (README.md of this folder), or regression-watch is retired.
# CONFIRM step of the scan (NOT queued by the scan's own line; queue it later as: regression-scan-888b-4971-20261102 SCRIPT=run_confirm.sh OUT=confirm-<A>-<B> A_SHA=<sha10> B_SHA=<sha10>).
# A/B of ONE adjacent pair of the scan (A = the SHA before the step, B = the step SHA; both must be in shas.txt, jars already held) with exactly the rule of the regression sweep (regression-sweep-4971f09ce2-laptop-20261101-full/run_ab.sh):
# ABBA (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, rounds 0..NROUNDS (default 12), then +2 until every figure has WANT (10) clean pairs, at most MAXR (22) (+ TOPUP); each pair holds the timed lock, night_gate before every run,
# every figure through tools/ab.py --noise. Units are the rows of sets.tsv (SETS=a,b / JDKS_ONLY=21 narrow them). Files: $OUT/<set>-jdk<J>/old.<k>.txt (A) and new.<k>.txt (B), as ab_jsonl.py of the sweep expects.
# Last step: confirm_score.py writes CONFIRM-<A>-<B>.md (sweep classification: REGRESSION = >= 10 clean pairs, CI above 1, median ratio >= 1.05; IMPROVED the mirror; FLAT; WEAK). No inbox event, no queue top-up, no swept-SHA change.
# Exit codes as run_ab.sh: 0 = ALLDONE, 1 = a pinned jar changed or a pair failed 3 times, 2 = library/argument problem, 4 = 3 empty runs in a row, 75 = paused by the deadline (the next runner start resumes).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); . "$R/laptop-night-queue-20261022/night_lib.sh"
: "${A_SHA:?A_SHA=<sha10 before the step>}"; : "${B_SHA:?B_SHA=<sha10 of the step>}"
SW=$R/regression-sweep-66e6cadca0-20261021; AJ=$SW/ab_jsonl.py; TOOLS=$R/../tools; NOISE=$HOME/build-scratch/laptop_noise.jsonl; RUNNER=${RW_RUN1:-$SW/run1.sh}
CORES=${CORES:-6-7}; T0=${CORES%-*}; T1=${CORES#*-}; OUT=${OUT:-confirm-$A_SHA-$B_SHA}; case $OUT in /*) ;; *) OUT=$H/$OUT;; esac; mkdir -p "$OUT"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}
touch "$H/STARTED"
libdir() { local d; for d in "$HOME/build-scratch/jars-$1/arcadedb-lib" "$HOME/build-scratch/tb-lib/$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
full() { awk -F'\t' -v s="$1" '$1 == s {print $2}' "$H/shas.txt"; }
PIN=""; for x in A B; do
  eval "s=\$${x}_SHA"; f=$(full "$s"); [ -n "$f" ] || { echo "$s is not in shas.txt"; exit 2; }
  l=$(libdir "$s") || { echo "no library for $s"; exit 2; }
  e=$(ls "$l"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); st=$(unzip -p "$e" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true)
  case "$st" in *"$f"*) ;; *) echo "engine jar of $s is stamped '$st', not $f: stop"; exit 2;; esac
  eval "L$x=\$l"; PIN="$PIN$(sha256sum "$e" | cut -c1-64) $x $s
"
done
if [ -s "$OUT/jars.sha" ]; then [ "$(cat "$OUT/jars.sha")" = "$(printf '%s' "$PIN")" ] || { echo "pinned jar changed since the first round: stop (jars.sha)"; exit 1; }; else printf '%s' "$PIN" > "$OUT/jars.sha"; fi
printf 'A %s (%s) B %s (%s)\ncores %s nice 0; %s; %s\n' "$A_SHA" "$LA" "$B_SHA" "$LB" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$OUT/arms.info"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat "$NIGHT_THERMAL") / 1000 )); }
EMPTY=0
one() { local arm=$1 k=$2 lib f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$arm" = old ]; then lib=$LA; else lib=$LB; fi
  night_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  ( export CORES NICE=0 XMX=$XMX MEM=$MEM TMO=$TMO GATE_WAIT=${GATE_WAIT:-1800}
    # shellcheck disable=SC2086
    "$RUNNER" "$PROG" "$lib" "$JDK" "$f" $ARGS > /dev/null 2>&1 )
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null; then rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; fi
  if ! grep -qE "$OKRE" "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK: 3 runs in a row without a figure line ($OKRE): stop (empty-run guard)"; exit 4; }; return 1; fi
  EMPTY=0; echo "$(date +%T) $SET jdk$JDK $arm round $k done"; }
# AB_COLS must be unset, not 0 (ab_jsonl.py tests it for non-empty)
analyse() { rm -rf "$O/jsonl"; env -u AB_COLS python3 "$AJ" "$O" > /dev/null 2>&1; : > "$O/ab-verdicts.log"
  [ -s "$O/jsonl/keys.txt" ] || return 0
  while IFS=$'\t' read -r i key; do echo "== $key" >> "$O/ab-verdicts.log"; python3 "$TOOLS/ab.py" "$O/jsonl/$i.jsonl" --noise "$NOISE" >> "$O/ab-verdicts.log" 2>&1; done < "$O/jsonl/keys.txt"; }
minclean() { python3 "$H/confirm_score.py" minclean "$O/ab-verdicts.log"; }
pair() { local k=$1 tries=0
  while :; do
    night_take || { echo "$(date +%T) deadline: $SET jdk$JDK round $k not started"; analyse; exit 75; }
    if [ $((k % 2)) = 0 ]; then one old "$k" && one new "$k"; else one new "$k" && one old "$k"; fi && { night_release; return 0; }
    night_release; rm -f "$O"/old.$k.* "$O"/new.$k.*; tries=$((tries + 1))
    [ "$tries" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK round $k failed 3 times: stop"; analyse; exit 1; }
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && { echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    echo "$(date +%T) round $k failed (try $tries), redo in 60 s"; sleep 60
  done; }
N=${NROUNDS:-12}; WANT=10; MAX=$(( ${MAXR:-22} + ${TOPUP:-0} ))
while IFS=$'\t' read -r SET JDK PROGREL ARGS TMO XMX MEM OKRE _; do
  case $SET in ''|'#'*) continue;; esac
  if [ -n "${SETS:-}" ]; then case ",$SETS," in *",$SET,"*) ;; *) continue;; esac; fi
  if [ -n "${JDKS_ONLY:-}" ]; then case ",$JDKS_ONLY," in *",$JDK,"*) ;; *) continue;; esac; fi
  case $PROGREL in @/*) PROG=$H/${PROGREL#@/};; *) PROG=$R/$PROGREL;; esac
  [ -f "$PROG" ] || { echo "program $PROG missing"; exit 2; }
  O=$OUT/$SET-jdk$JDK; mkdir -p "$O"; echo "$(date +%T) == $SET jdk$JDK: rounds 0..$N, then +2 up to $MAX until $WANT clean pairs"
  for k in $(seq 0 "$N"); do pair "$k"; done
  analyse; k=$N
  while [ "$k" -lt "$MAX" ]; do [ "$(minclean)" -ge "$WANT" ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
  analyse
done < "$H/sets.tsv"
python3 "$H/confirm_score.py" report "$H" "$OUT" "$A_SHA" "$B_SHA" && echo ALLDONE
