#!/usr/bin/env bash
# REMOVE WHEN: the upstream PR for #10661 is merged or withdrawn. Study: pending-insert young-GC copy work; A = upstream main, B = main + the fix (pairs.txt), rule in README.md (written before any run).
# Queue study (laptop-night-queue-20261022): `10661-fix-ab-laptop-20261025 OUT=ab`. Resumable (finished runs are skipped), deadline-aware (NIGHT_DEADLINE, set by the queue runner; exit 75 = paused, the next runner start resumes), exit 0 = ALLDONE,
# 1 = a pinned jar changed or a round failed 3 times, 2 = a library is missing and its build failed. Missing libraries are built here through tools/quiet_build.sh (build.sh, about 5-10 min each).
# Protocol of the laptop studies (traversal-bisect-20261023/run_ab.sh): ABBA (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, cores 6-7 nice 0, container -m 4g / -Xmx3g, rounds 0..NROUNDS (default 14),
# then +2 until the headline figure (grep -E 'young GC pauses') has >= 10 clean pairs, at most MAXR (default 30); every figure goes through tools/ab.py --noise. Each ROUND holds the shared timed lock
# (night_take / night_release) and each ARM runs behind night_arm_gate (cools the second arm to within 2 C of the first, DECISIONS #214).
# Env: OUT (default ab), NROUNDS, MAXR, CORES (default 6-7; dry runs only), NIGHT_DRY=1 (no gates, dry runs: no timing claim), NIGHT_LOCK (dry runs: a scratch lock), PAIR (default fix), JDK (default 21).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
PAIR=${PAIR:-fix}; JDK=${JDK:-21}; N=${NROUNDS:-14}; MAX=${MAXR:-30}; CORES=${CORES:-6-7}; T0=${CORES%-*}; T1=${CORES#*-}; TOOLS=$H/../../tools
OUT=${OUT:-ab}; case $OUT in /*) ;; *) OUT=$H/$OUT;; esac; O=$OUT; mkdir -p "$O"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}
set -- $(pair_shas "$PAIR"); SA=${1:-}; SB=${2:-}; [ -n "$SB" ] || { echo "unknown pair $PAIR"; exit 2; }
ensure() { libdir "$1" > /dev/null || NEED_GB=7 JOB_MEM_GB=8 HEAVY_CPUS=8-13 bash "$TOOLS/quiet_build.sh" bash "$H/build.sh" "$1" > "$H/build-$1.log" 2>&1; libdir "$1"; }
LA=$(ensure "$SA") || { echo "no library for A $SA (see build-$SA.log)"; exit 2; }
LB=$(ensure "$SB") || { echo "no library for B $SB (see build-$SB.log)"; exit 2; }
EA=$(ls "$LA"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1); EB=$(ls "$LB"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
PIN="$(sha256sum "$EA" | cut -c1-64) A $SA
$(sha256sum "$EB" | cut -c1-64) B $SB
$(sha256sum "$PROG" | cut -c1-64) PendingInsertGC.java"
if [ -s "$O/jars.sha" ]; then [ "$(cat "$O/jars.sha")" = "$PIN" ] || { echo "pinned jar changed since the first round: stop (jars.sha)"; exit 1; }; else echo "$PIN" > "$O/jars.sha"; fi
printf 'pair %s: A %s (%s) B %s (%s)\njdk %s image eclipse-temurin:%s-jdk, args %s, flags -XX:+UseSerialGC -Xmn48m, heap -Xmx3g in 4g, cores %s nice 0\n%s; %s\n' "$PAIR" "$SA" "$LA" "$SB" "$LB" "$JDK" "$JDK" "$PROG_ARGS" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$O/arms.info"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
EMPTY=0
one() { local arm=$1 k=$2 lib f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$arm" = old ]; then lib=$LA; else lib=$LB; fi
  night_arm_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  # shellcheck disable=SC2086
  ( export CORES NICE=0 XMX=3g MEM=4g TMO=1800 GATE_WAIT=${GATE_WAIT:-1800} JVMFLAGS="-XX:+UseSerialGC -Xmn48m"
    "$RUN1" "$PROG" "$lib" "$JDK" "$f" $PROG_ARGS > /dev/null 2>&1 )
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  grep -q '^# exit 0' "$f.txt" 2>/dev/null || { rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; }   # SKIPPED (memory gate), a crash, a timeout: the round is redone
  if ! grep -q '^RESULT' "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && { echo "$(date +%T) 3 runs in a row without a RESULT line: stop (empty-run guard)"; exit 4; }; return 1; fi
  EMPTY=0; echo "$(date +%T) $PAIR jdk$JDK $arm round $k done"; }
analyse() { rm -rf "$O/jsonl"; env -u AB_COLS python3 "$AJ" "$O" > /dev/null 2>&1; : > "$O/ab-verdicts.log"
  [ -s "$O/jsonl/keys.txt" ] || return 0
  while IFS=$'\t' read -r i key; do echo "== $key" >> "$O/ab-verdicts.log"; python3 "$TOOLS/ab.py" "$O/jsonl/$i.jsonl" --noise "$NOISE" >> "$O/ab-verdicts.log" 2>&1; done < "$O/jsonl/keys.txt"; }
head_clean() { awk '/^== /{p=($0 ~ /young GC pauses/)} p && /clean pairs/{c=$3; gsub(",","",c)} END{print c+0}' "$O/ab-verdicts.log"; }
pair() { local k=$1 tries=0
  while :; do
    night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
    if [ $((k % 2)) = 0 ]; then one old "$k" && one new "$k"; else one new "$k" && one old "$k"; fi && { night_release; return 0; }
    night_release; rm -f "$O"/old.$k.* "$O"/new.$k.*; tries=$((tries + 1))
    [ "$tries" -ge 3 ] && { echo "$(date +%T) round $k failed 3 times: stop"; analyse; exit 1; }
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && { echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    echo "$(date +%T) round $k failed (try $tries), redo in 60 s"; sleep 60
  done; }
for k in $(seq 0 "$N"); do pair "$k"; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do [ "$(head_clean)" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; python3 "$H/summ.py" "$O" > "$O/summary.txt" 2>&1
{ cat "$O/summary.txt"; grep -E "^==|clean pairs|median ratio|VERDICT|COLLISION" "$O/ab-verdicts.log"; } > "$O/ab.txt"; cat "$O/ab.txt"; echo ALLDONE
