#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab-laptop study (README in this folder) is finished and its figure is in the report.
# run_ab.sh: three arms A = no AOT cache, B1 = cache trained on the broad workload, B2 = cache trained on the tiny (cold-start) workload; all on the merged-main wheel (env.sh). Protocol as ../jvm-aot-ab-20261022/run_ab.sh:
# one run = one fresh process; order per round even A,B1,B2, odd B2,B1,A; round 0 dropped by ab.py; cores 6,7, nice 0; 12 rounds then +2 until every figure has >= 10 clean pairs, at most MAXR (default 20).
# Night queue changes: caches are created ONCE (marker $CACHE_DIR/READY; later nights only verify them, and refuse to rebuild once any round exists, so every round of a study uses the same two files); each ROUND
# holds the shared timed lock (night_lib.sh); gates are night_gate; no round starts after $NIGHT_DEADLINE; a round that cannot finish by DEADLINE + 30 min is deleted whole; the script then exits 75 (resumed next night).
# Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (wheel hash changed, cache unusable). OUT=<dir> (default ./ab), MAXR=<n>, NROUNDS=<n> (default 12; dry runs only).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-20}; O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}
( cd "$H" && sha256sum -c SHA256SUMS ) || { echo "pinned wheel changed: stop"; exit 1; }
verify() { local n rc=0; for n in broad tiny; do ARCADEDB_JVM_ARGS="-XX:AOTCache=$CACHE_DIR/$n.aot -XX:AOTMode=on" CPUS=$CPUS taskset -c $CPUS nice -n 0 "$H/py.sh" probe.py 2>&1 | grep -a -q "CHECK ok" || rc=1; done; return $rc; }
night_take || { echo "$(date +%T) deadline before the cache step"; exit 75; }
if [ -s "$CACHE_DIR/READY" ]; then
  verify || { if ls "$O"/B?.*.txt > /dev/null 2>&1; then echo "cache unusable after rounds exist: stop"; night_release; exit 1; fi; rm -f "$CACHE_DIR/READY"; }
fi
if [ ! -s "$CACHE_DIR/READY" ]; then
  CPUS=$CPUS "$H/mkcache.sh" || { echo "cache creation or verification failed: stop"; night_release; exit 1; }
  date '+%F %T' > "$CACHE_DIR/READY"
fi
night_release
{ echo "wheel $WHEEL (python $PYV)"; cat "$CACHE_DIR/creation.txt"; ls -l "$CACHE_DIR"/*.aot; sha256sum "$CACHE_DIR"/*.aot; echo "cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; cat "$H/SHA256SUMS"; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local arm=$1 k=$2 f=$O/$1.$2 rc; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  CPUS=$CPUS "$H/run_one.sh" "$arm" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1; night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  if [ $((k % 2)) = 0 ]; then one A $k && one B1 $k && one B2 $k; else one B2 $k && one B1 $k && one A $k; fi || { night_release; rm -f "$O"/*.$k.txt "$O"/*.$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
