#!/usr/bin/env bash
# REMOVE WHEN: the openj9-ab-laptop study (README in this folder) is finished and its ratios are in the report.
# run_ab.sh: A = published 26.10.2 JVM wheel (Temurin HotSpot), B = the same wheel on Semeru OpenJ9 with a warmed shared class cache (env.sh, README.md). Ratio B/A above 1 = OpenJ9 is worse (every figure is lower-is-better).
# One run = five fresh processes (cold, oltp, sql, graph, vec; run_one.sh). ABBA: even rounds A,B; odd rounds B,A. Round 0 is dropped by ab.py. Cores 6,7, nice 0. Rounds 0..NROUNDS (default 12), then +2 rounds until every
# figure has >= 10 clean pairs, at most round MAXR (default 20; a given NROUNDS caps the top-up unless MAXR is given: dry runs). Each ROUND holds the shared timed lock (night_lib.sh night_take/night_release); night_gate runs before
# every process; no round starts after $NIGHT_DEADLINE; a round that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75 (resumed by the queue; finished runs are skipped, an incomplete round is deleted at start).
# The shared class cache is created ONCE (untimed warm-up under the lock, marker $SCC_DIR/READY), verified at every later start, and never rebuilt once a round exists, so every B run of the study uses the same cache.
# Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (a pinned file changed, the cache is unusable, or 3 processes in a row without a RESULT line), 4 = a row carries another java.vm.name than its arm intends. OUT (default ab), CPUS (default 6,7).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-20}}; [ "$MAX" -lt "$N" ] && MAX=$N; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O" "$BASE/work"; TOOLS=$H/../../tools; export EMPTY_FILE=$O/.empty; echo 0 > "$EMPTY_FILE"
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned wheel changed: stop"; exit 1; }
nice -n 19 bash "$H/prep.sh" || exit 1
verify() { ARCADEDB_JVM_ARGS="$SCC_RUN_ARGS" "$H/py.sh" B probe.py cold 2>&1 | tee "$SCC_DIR/verify-last.log" | grep -a -q "^CHECK ok cold" && ! grep -a -q "JVMJ9VM" "$SCC_DIR/verify-last.log"; }
night_take || { echo "$(date +%T) deadline before the cache step"; exit 75; }
if [ -s "$SCC_DIR/READY" ]; then
  verify || { if ls "$O"/B.*.txt > /dev/null 2>&1; then echo "shared class cache unusable after rounds exist: stop"; night_release; exit 1; fi; rm -f "$SCC_DIR/READY"; }
fi
if [ ! -s "$SCC_DIR/READY" ]; then
  "$H/mkcache.sh" || { echo "cache creation or verification failed: stop"; night_release; exit 1; }
  date '+%F %T' > "$SCC_DIR/READY"
fi
night_release
{ echo "A wheel $WHEEL_A (Temurin HotSpot, jvm.py defaults: -Xmx4g, -XX:+UseCompactObjectHeaders, G1)"; echo "B wheel $WHEEL_B (Semeru OpenJ9 0.61.0, jvm.py defaults: -Xmx4g, gencon; compact-headers flag ignored) + ARCADEDB_JVM_ARGS=$SCC_RUN_ARGS"
  echo "python $PYV, JPype1 $JP, numpy $NP; trees A $TREE_SHA_A B $TREE_SHA_B"; echo "cpus $CPUS, nice ${NICE:-0}; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo); started $(date '+%F %T')"
  echo "-- shared class cache ($SCC_DIR, created $(cat "$SCC_DIR/READY"))"; cat "$SCC_DIR/creation.txt"; echo "-- SHA256SUMS"; cat "$H/SHA256SUMS"; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 -I "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
round_complete() { [ -s "$O/A.$1.meta" ] && [ -s "$O/B.$1.meta" ]; }
drop_round() { rm -f "$O/A.$1.txt" "$O/A.$1.meta" "$O/B.$1.txt" "$O/B.$1.meta"; }
sweep() { local f k; for f in "$O"/[AB].*.txt "$O"/[AB].*.meta; do [ -e "$f" ] || continue; k=${f%.*}; k=${k##*.}; round_complete "$k" || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_round "$k"; }; done; }
one() { local arm=$1 k=$2 f=$O/$1.$2 rc t0 p0 m0
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  RAW="" "$H/run_one.sh" "$arm" > "$f.txt"; rc=$?
  case $rc in 0) ;; 3) return 1;; *) night_release; echo "$(date +%T) run_one $arm round $k exited $rc: stop (see $f.txt)"; exit $rc;; esac
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1; round_complete "$k" && return 0; night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
  if [ $((k % 2)) = 0 ]; then one A $k && one B $k; else one B $k && one A $k; fi || { night_release; drop_round "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release; }
sweep
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
