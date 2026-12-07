#!/usr/bin/env bash
# REMOVE WHEN: regression-watch is retired (README in the bench/regression-watch folder). A study of the upstream regression watch: A (older) against B (newer) upstream commit, the figure sets of figures.tsv for MODE (short|full) of sweep.env.
# Queue study (laptop-night-queue-20261022): resumable, deadline-aware (NIGHT_DEADLINE; exit 75 = paused, the next runner start resumes), exit 0 = ALLDONE, 1 = a pinned jar changed or a round failed 3 times, 2 = library missing, 4 = 3 runs in a row without a figure line.
# Protocol of the laptop studies (traversal-bisect-20261023/run_ab.sh): ABBA (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, cores 6-7 nice 0, container -Xmx/-m per row, rounds 0..n0, then +2 until every keyed figure has `want` clean pairs, at most nmax (+TOPUP),
# every figure through tools/ab.py --noise; each ROUND holds the shared timed lock (night_take / night_release), night_gate runs before every timed run. The last step (score.py) writes SUMMARY.md, the inbox event and the state.
# Env: OUT (default ab), TOPUP (extra rounds on the cap), NROUNDS / MAXR (override n0 / nmax), SETS=a,b (only these sets), JDKS_OVERRIDE=21 (run the chosen sets on these JDKs instead of figures.tsv's), CORES (default 6-7; dry runs only), NIGHT_DRY=1 (no gates: dry runs, no timing claim), NIGHT_LOCK (dry runs: scratch lock), RW_NO_CI=1 (jars.sh builds locally), RW_RUN1=<run1.sh copy without the quiet-flag wait> (dry runs inside quiet_build).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/sweep.env"; R=$(dirname "$H"); . "$R/laptop-night-queue-20261022/night_lib.sh"
TOOLS=$R/../tools; SW=$R/regression-sweep-66e6cadca0-20261021; AJ=$SW/ab_jsonl.py; NOISE=$HOME/build-scratch/laptop_noise.jsonl
# 2026-12-01, this kit only: arm-<OUT>.env (an extra arm: main against main plus one pull request, on the sets it names) overrides A, B and SETS, and has its own jar pin jars-<OUT>.sha
OUTNAME=${OUT:-ab}; JARPIN=$H/jars.sha; if [ -f "$H/arm-$OUTNAME.env" ]; then . "$H/arm-$OUTNAME.env"; JARPIN=$H/jars-$OUTNAME.sha; fi
CORES=${CORES:-6-7}; T0=${CORES%-*}; T1=${CORES#*-}; OUT=${OUT:-ab}; case $OUT in /*) ;; *) OUT=$H/$OUT;; esac; mkdir -p "$OUT"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}
touch "$H/STARTED"
libdir() { local d; for d in "$HOME/build-scratch/jars-$1/arcadedb-lib" "$HOME/build-scratch/tb-lib/$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
ensure() { libdir "$1" > /dev/null || bash "$H/jars.sh" "$1" "$2" > "$H/jars-$1.log" 2>&1; libdir "$1"; }
LA=$(ensure "$A_SHA" "$A_FULL") || { echo "no library for A $A_SHA (see jars-$A_SHA.log)"; exit 2; }
LB=$(ensure "$B_SHA" "$B_FULL") || { echo "no library for B $B_SHA (see jars-$B_SHA.log)"; exit 2; }
EA=$(ls "$LA"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); EB=$(ls "$LB"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)
PIN="$(sha256sum "$EA" | cut -c1-64) A $A_SHA
$(sha256sum "$EB" | cut -c1-64) B $B_SHA"
if [ -s "$JARPIN" ]; then [ "$(cat "$JARPIN")" = "$PIN" ] || { echo "pinned jar changed since the first round: stop ($JARPIN)"; exit 1; }; else echo "$PIN" > "$JARPIN"; fi
printf 'mode %s: A %s (%s) B %s (%s)\ncores %s nice 0; %s; %s\n' "$MODE" "$A_SHA" "$LA" "$B_SHA" "$LB" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$OUT/arms.info"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
EMPTY=0
# one ARM K: skipped when finished. 1 = redo the round (memory gate SKIPPED, crash, timeout, deadline); an exit-0 run without a figure line counts toward the empty-run guard (3 in a row: exit 4)
one() { local arm=$1 k=$2 lib f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$arm" = old ]; then lib=$LA; else lib=$LB; fi
  night_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  ( export CORES NICE=0 XMX=$XMX MEM=$MEM TMO=$TMO GATE_WAIT=${GATE_WAIT:-1800};   # run1.sh's memory gate (MemAvailable - cap >= 8 GiB) waits GATE_WAIT s, default 60: three SKIPPED rounds would end the study (exit 1) on a busy laptop
    for kv in "${ENVS[@]}"; do [ "$kv" = - ] || export "$kv"; done
    # shellcheck disable=SC2086
    "$RUNNER" "$PROG" "$lib" "$JDK" "$f" $ARGS > /dev/null 2>&1 )
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null; then rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; fi
  if ! grep -qE "$OKRE" "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK: 3 runs in a row without a figure line ($OKRE): stop (empty-run guard)"; exit 4; }; return 1; fi
  EMPTY=0; echo "$(date +%T) $SET jdk$JDK $arm round $k done"; }
# AB_COLS must be unset, not 0: ab_jsonl.py tests it for non-empty (AB_COLS=0 switched it to --cols: 0 keys in the 2026-10-23 dry run)
analyse() { rm -rf "$O/jsonl"; if [ "$COLS" = 1 ]; then AB_COLS=1 python3 "$AJ" "$O" > /dev/null 2>&1; else env -u AB_COLS python3 "$AJ" "$O" > /dev/null 2>&1; fi; : > "$O/ab-verdicts.log"
  [ -s "$O/jsonl/keys.txt" ] || return 0
  while IFS=$'\t' read -r i key; do printf '%s' "$key" | grep -qE "$KEYRE" || continue; echo "== $key" >> "$O/ab-verdicts.log"; python3 "$TOOLS/ab.py" "$O/jsonl/$i.jsonl" --noise "$NOISE" >> "$O/ab-verdicts.log" 2>&1; done < "$O/jsonl/keys.txt"; }
minclean() { python3 "$H/score.py" minclean "$O/ab-verdicts.log"; }
pair() { local k=$1 tries=0
  while :; do
    night_take || { echo "$(date +%T) deadline: $SET jdk$JDK round $k not started"; analyse; exit 75; }
    if [ $((k % 2)) = 0 ]; then one old "$k" && one new "$k"; else one new "$k" && one old "$k"; fi && { night_release; return 0; }
    night_release; rm -f "$O"/old.$k.* "$O"/new.$k.*; tries=$((tries + 1))
    [ "$tries" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK round $k failed 3 times: stop"; analyse; exit 1; }
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && { echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    echo "$(date +%T) round $k failed (try $tries), redo in 60 s"; sleep 60
  done; }
while IFS=$'\t' read -r SET RMODE JDKS PROGREL ARGS ENVSTR RUNKIND N0 WANT NMAX TMO XMX MEM OKRE KEYRE COLS; do
  case $SET in ''|'#'*) continue;; esac
  [ "$RMODE" = both ] || [ "$RMODE" = "$MODE" ] || continue
  [ -z "${SETS:-}" ] || case ",$SETS," in *",$SET,"*) ;; *) continue;; esac
  [ -n "${JDKS_OVERRIDE:-}" ] && JDKS=$JDKS_OVERRIDE   # a both-JDK confirmation of a set that figures.tsv runs on one JDK (2026-10-29: gavlsqbshape on 21)
  [ "$ARGS" = - ] && ARGS=""; case $PROGREL in @/*) PROG=$H/${PROGREL#@/};; *) PROG=$R/$PROGREL;; esac
  IFS=';' read -ra ENVS <<< "$ENVSTR"; if [ "$RUNKIND" = wrap ]; then RUNNER=$SW/wrap.sh; else RUNNER=$SW/run1.sh; fi
  [ -n "${RW_RUN1:-}" ] && RUNNER=$RW_RUN1   # dry runs under quiet_build only: a run1.sh copy that does not wait for the quiet flag (the dry run itself holds it)
  N=${NROUNDS:-$N0}; MAX=$(( ${MAXR:-$NMAX} + ${TOPUP:-0} ))
  for JDK in ${JDKS//,/ }; do
    O=$OUT/$SET-jdk$JDK; mkdir -p "$O"; echo "$(date +%T) == $SET jdk$JDK: rounds 0..$N, then +2 up to $MAX until $WANT clean pairs"
    for k in $(seq 0 "$N"); do pair "$k"; done
    analyse; k=$N
    while [ "$k" -lt "$MAX" ]; do [ "$(minclean)" -ge "$WANT" ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
    analyse
  done
done < "$H/figures.tsv"
# 2026-12-01, this kit only: the legacy night queue is retired (the Tower drives the lane), so the scorer must neither write its queue.txt nor start its service: QUEUE (sweep.env) is a file of this
# study, RW_NO_START=1, and the ONE top-up of a weak sweep runs here, in the same job (TOPUP=10, as the queue line did).
rm -f "$H/topup-queue.txt"
RW_NO_START=1 python3 "$H/score.py" score "$H" "$OUT" || exit 1
if [ -s "$H/topup-queue.txt" ] && [ -z "${TOPUP:-}" ]; then echo "weak figure(s): the one top-up (TOPUP=10) runs now"; exec env OUT="$OUTNAME" TOPUP=10 bash "$H/run_ab.sh"; fi
echo ALLDONE
