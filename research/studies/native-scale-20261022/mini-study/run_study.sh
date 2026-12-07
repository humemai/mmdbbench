#!/usr/bin/env bash
# run_study.sh CELL ARM_A ARM_B --threads T --scale small|medium|big --heap 8g [--xmn 2g] [-n ROUNDS] [-m MAX_ROUNDS] [-c MIN_CLEAN]
#   One A/B cell of the native-vs-JVM scale study: interleaved ABBA rounds (A,B / B,A / A,B ...), round 0 is the warm-up that ab.py drops, each run a fresh process
#   (`uv run --with <wheel>`), NO core pinning below the whole machine (taskset -c 0-19: the point is G1's parallel collector against Serial GC on every core),
#   same heap (-Xmx) for both arms. ROUNDS default 12; then rounds are added one at a time while fewer than MIN_CLEAN (default 10) clean pairs remain on the first figure (after
#   ab.py's --noise filter and its throttle/temperature rules), up to MAX_ROUNDS (default 20). Resumable: a run with a non-empty .txt and .meta is skipped.
#   ARMS: jvm (G1, -Xmx), native (Serial GC, -Xmx), native-xmn (native + -Xmn $XMN, default a quarter of the heap).
#   Needs WHEEL_JVM=<arcadedb_embedded wheel> and WHEEL_NATIVE=<arcadedb_embedded_native wheel>. Output ab/<CELL>/: A.k.txt A.k.full A.k.gc A.k.meta fig-*.jsonl ab.txt.
#   Start only in mini's alone slot (nothing else running): it uses all 20 threads and up to HEAP + about 6 GB of RAM.
set -u
H=$(cd "$(dirname "$0")" && pwd); [ -r "$HOME/ab-2610/conf/env.sh" ] && . "$HOME/ab-2610/conf/env.sh"
CELL=${1:?cell}; AA=${2:?armA}; BB=${3:?armB}; shift 3
T=1; SCALE=medium; HEAP=8g; XMN=""; N=12; MAX=20; MINC=10
while [ $# -gt 0 ]; do case $1 in --threads) T=$2; shift 2;; --scale) SCALE=$2; shift 2;; --heap) HEAP=$2; shift 2;; --xmn) XMN=$2; shift 2;; -n) N=$2; shift 2;; -m) MAX=$2; shift 2;; -c) MINC=$2; shift 2;; *) echo "bad arg $1" >&2; exit 2;; esac; done
: "${WHEEL_JVM:?}" "${WHEEL_NATIVE:?}"; [ "$MAX" -lt "$N" ] && MAX=$N
[ -z "$XMN" ] && XMN=$(( ${HEAP%g} / 4 ))g
O=${OUT:-$H/ab}/$CELL; mkdir -p "$O"; DB=${DBDIR:-$HOME/ab-2610/scratch/native-scale-db}; mkdir -p "$DB"
printf 'cell %s\nA %s\nB %s\nthreads %s\nscale %s\nheap %s\nxmn %s\nwheel_jvm %s\nwheel_native %s\ncpus 0-19\n' "$CELL" "$AA" "$BB" "$T" "$SCALE" "$HEAP" "$XMN" "$WHEEL_JVM" "$WHEEL_NATIVE" > "$O/arms.txt"
CPUS=0-19; THR=(0 2 4 6 8 10)   # one core of each physical P-core pair: the throttle counters are per core (E cores have none). 2026-10-25: .meta records ncores = ${#THR[@]} so ab.py scales the throttled share per 2 cores
thr() { local s=0 c; for c in "${THR[@]}"; do s=$(( s + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms 2>/dev/null || echo 0) )); done; echo $s; }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone1/temp) / 1000 )); }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl); fl=""
    case $f in fig-docs_rows_per_s|fig-graph_rows_per_s|fig-reads_per_s|fig-vec_search_per_s) fl="--higher-is-better";; esac
    { echo "== $f"; python3 "$H/../../../tools/ab.py" "$j" --noise "${NOISE:-$HOME/ab-2610/scratch/mini_noise.jsonl}" $fl 2>&1; } >> "$O/ab.txt"; done; }
clean_pairs() { awk '/^== fig-total_s$/{on=1;next} /^==/{on=0} on && /^clean pairs/{gsub(",","",$3); print $3; exit}' "$O/ab.txt"; }
# the run of one arm: backend and run-time options per arm
launch() { local arm=$1 f=$2 W P extra=""
  case $arm in native-xmn) extra="-Xmn$XMN"; esac
  if [ "${arm%%-*}" = native ]; then W=$WHEEL_NATIVE; export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP -XX:+PrintGC $extra"
  else W=$WHEEL_JVM; export ARCADEDB_JVM_ARGS="-Xmx$HEAP -Xlog:gc*,gc+init:file=$f.gc:time,uptime"; fi
  ( cd "$H" && taskset -c $CPUS nice -n 0 uv run --no-project --python 3.12 --with numpy --with "$W" python scale_ab.py --arm "$arm" --threads "$T" --scale "$SCALE" --dbdir "$DB" ) ; }
one() { local lab=$1 arm=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  python3 -I "$H/../../../tools/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2
  local g0=$SECONDS; while [ "$(temp)" -gt ${GATE_C:-70} ] && [ $((SECONDS - g0)) -lt ${GATE_CAP_S:-600} ]; do sleep 5; done
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  launch "$arm" "$f" > "$f.full" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"ncores\": ${#THR[@]}}" > "$f.meta"
  grep -a -E "^RESULT |^CHECK ok|^INFO counts|Error|Exception" "$f.full" > "$f.txt"
  [ -f "$f.gc" ] || true; echo "$(date +%T) $CELL $lab=$arm round $k done"; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then one A "$AA" $k; one B "$BB" $k; else one B "$BB" $k; one A "$AA" $k; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do cp=$(clean_pairs); [ "${cp:-0}" -ge "$MINC" ] && break; k=$((k + 1)); pair $k; analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"
