#!/usr/bin/env bash
# REMOVE WHEN: the indexed point-lookup regression between e5040d0339 and d9faba8ca3 is bisected, filed (or ruled out) and verified (README in this folder).
# run_ab.sh A B   (sha10 of the older and the newer arm; jar sets in ~/build-scratch/jars-<sha>): LookupProbe `200000` (v2 of the regression watch's watch-lookup unit: 200000 vertices once, then 10 passes x 100000 lookups by id for SQL and for openCypher; JDK 25, -Xmx2g in a 3g container) against the engine library of A (older, "old") and of B (newer, "new"), one JVM run per arm per round.
# Protocol of the laptop studies (traversal-bisect-20261023/run_ab.sh): ABBA (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, cores 6-7, nice 0, rounds 0..NROUNDS (default 12), then +2 until the gating figure
# (SQL warm_ms; all six figures go through ab.py) has >= 10 clean pairs, at most MAXR (default 20). Every figure goes through tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl.
# Each ROUND holds the shared timed lock (night_lib.sh night_take / night_release), night_gate runs before every timed run (quiet_build flag, quiet sampler, 65 C).
# Not a night-queue study: NIGHT_DEADLINE defaults to now + 8 h (chain.sh sets it). Exit 0 = ALLDONE, 75 = paused at the deadline (rerun: finished runs are skipped), 1 = a pinned jar changed or a round failed 3 times,
# 2 = bad arguments / library missing, 4 = 3 runs in a row without a RESULT line (empty-run guard).
# Env: OUT=<dir> (default ab/A-B), MAXR, NROUNDS, CORES (default 6-7; dry runs only), NIGHT_DRY=1 (no gates, dry runs: no timing claim), NIGHT_LOCK (dry runs: a scratch lock), RW_RUN1 (dry runs inside quiet_build: run1-nowait.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
SA=${1:?A sha10}; SB=${2:?B sha10}; N=${NROUNDS:-12}; MAX=${MAXR:-20}; CORES=${CORES:-6-7}; T0=${CORES%-*}; T1=${CORES#*-}; TOOLS=$H/../../tools
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}
LA=$(libdir "$SA") || { echo "no library for $SA (jars-$SA): bash ../regression-sweep-d9faba8ca3-laptop-20261024/jars.sh"; exit 2; }
LB=$(libdir "$SB") || { echo "no library for $SB (jars-$SB): bash ../regression-sweep-d9faba8ca3-laptop-20261024/jars.sh"; exit 2; }
O=${OUT:-$H/ab/$SA-$SB}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"
EA=$(ls "$LA"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1); EB=$(ls "$LB"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
PIN="$(sha256sum "$EA" | cut -c1-64) A $SA
$(sha256sum "$EB" | cut -c1-64) B $SB
$(sha256sum "$PROG" | cut -c1-64) LookupProbe.java"
if [ -s "$O/jars.sha" ]; then [ "$(cat "$O/jars.sha")" = "$PIN" ] || { echo "pinned jar changed since the first round: stop (jars.sha)"; exit 1; }; else echo "$PIN" > "$O/jars.sha"; fi
printf 'pair A %s (%s) B %s (%s)\njdk 25 image eclipse-temurin:25-jdk, args %s, heap -Xmx2g in 3g, cores %s nice 0\n%s; %s\n' "$SA" "$LA" "$SB" "$LB" "$PROG_ARGS" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$O/arms.info"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
EMPTY=0
one() { local arm=$1 k=$2 lib f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$arm" = old ]; then lib=$LA; else lib=$LB; fi
  night_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  # GATE_WAIT: run1.sh's memory gate (MemAvailable - cap >= 8 GiB) waits this long; the default 60 s would end the study (3 SKIPPED rounds) on a busy laptop
  # shellcheck disable=SC2086
  CORES=$CORES NICE=0 XMX=2g MEM=3g TMO=600 GATE_WAIT=${GATE_WAIT:-1800} bash "$RUN1" "$PROG" "$lib" 25 "$f" $PROG_ARGS > /dev/null 2> "$f.run1.err"   # stderr kept (a failed round keeps it as fail.<arm>.<k>.<n>.err)
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  grep -q '^# exit 0' "$f.txt" 2>/dev/null || { mv "$f.run1.err" "$O/fail.$arm.$k.$(date +%s).err" 2>/dev/null; cp "$f.raw" "$O/fail.$arm.$k.$(date +%s).raw" 2>/dev/null; rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; }
  rm -f "$f.run1.err"   # SKIPPED (memory gate), a crash, a timeout: the round is redone
  if ! grep -q '^RESULT' "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && { echo "$(date +%T) 3 runs in a row without a RESULT line: stop (empty-run guard, see $O/*.empty.*)"; exit 4; }; return 1; fi
  EMPTY=0; echo "$(date +%T) $SA-$SB $arm round $k done"; }
pair() { local k=$1 tries=0
  while :; do
    night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
    if [ $((k % 2)) = 0 ]; then one old "$k" && one new "$k"; else one new "$k" && one old "$k"; fi && { night_release; return 0; }
    night_release; rm -f "$O"/old.$k.* "$O"/new.$k.*; tries=$((tries + 1))
    [ "$tries" -ge 3 ] && { echo "$(date +%T) round $k failed 3 times: stop"; analyse; exit 1; }
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && { echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    echo "$(date +%T) round $k failed (try $tries), redo in 60 s"; sleep 60
  done; }
analyse() { rm -rf "$O/jsonl"; env -u AB_COLS python3 "$AJ" "$O" > /dev/null 2>&1; : > "$O/ab-verdicts.log"   # AB_COLS must be unset, not 0
  [ -s "$O/jsonl/keys.txt" ] || return 0
  while IFS=$'\t' read -r i key; do echo "== $key" >> "$O/ab-verdicts.log"; python3 "$TOOLS/ab.py" "$O/jsonl/$i.jsonl" --noise "$NOISE" >> "$O/ab-verdicts.log" 2>&1; done < "$O/jsonl/keys.txt"; }
head_clean() { awk -v k="$HEADKEY" '/^== /{p=(index($0,k)>0)} p && /clean pairs/{c=$3; gsub(",","",c)} END{print c+0}' "$O/ab-verdicts.log"; }
for k in $(seq 0 "$N"); do pair "$k"; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do [ "$(head_clean)" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; bash "$H/verdict.sh" "$O"; grep -E "^==|clean pairs|median ratio|VERDICT|COLLISION" "$O/ab-verdicts.log" | head -60; echo ALLDONE
