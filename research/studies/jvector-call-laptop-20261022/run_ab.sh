#!/usr/bin/env bash
# REMOVE WHEN: the jvector native-call-overhead PR (../jvector-402-20261021/JVECTOR-PR-DRAFT.md, datastax/jvector#771) is opened, merged or dropped.
# run_ab.sh: laptop night-queue copy of ../jvector-402-20261021/ab_jvector_call.sh (that file is untouched; it was written for mini P-cores). Same JMH jars and arms: NativeDistanceBenchmark, squareL2 and dotProduct at 128, 768, 1536 dims,
# ns per distance call (lower is better); arms base / wrapper / head / panama (= head jar with -Djvector.enable_native_vectorization=false), one fresh JMH fork per run in the rotating order of the original (6 permutations by round).
# Changes: cores 6,7 (the laptop's timed E-core pair; the verdicts are E-core verdicts, not mini P-core ones: the container sees 2 CPUs), container names nightq-jvcall-* (the nightly ignores them), each ROUND (four runs, about 7 min)
# holds the shared timed lock (night_lib.sh), gates are night_gate, no round after $NIGHT_DEADLINE, a round that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75 (resumed next night; finished runs are
# skipped), the jars are hash-checked (SHA256SUMS). Rounds 0..12 (round 0 is the warm-up ab.py drops), then +1 until every figure has >= 10 clean pairs (MINCLEAN from to_jsonl_jvcall.py --clean), at most MAXR (default 20).
# Exit 0 = ALLDONE (ab.txt = the verdict blocks), 75 = paused, 1 = refused. Env: OUT (default ./ab), MAXR, NROUNDS (default 12; dry runs), JMH_EXTRA, JARS, JAVA_IMG, CPUS (default 6,7), NIGHT_DRY=1 (no gates).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/../laptop-night-queue-20261022/night_lib.sh"
JARS=${JARS:-$HOME/build-scratch/jvector-call-jars}; CPUS=${CPUS:-6,7}; JAVA_IMG=${JAVA_IMG:-eclipse-temurin:25-jdk}; N=${NROUNDS:-12}; MAX=${MAXR:-20}
JMH_EXTRA=${JMH_EXTRA:-"-f 1 -wi 3 -w 2s -i 5 -r 2s"}; O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; T0=${CPUS%,*}; T1=${CPUS#*,}
( cd "$H" && sha256sum -c SHA256SUMS ) || { echo "jvector jars changed: stop"; exit 1; }
{ echo "jars $JARS ($JAVA_IMG, cores $CPUS, JMH $JMH_EXTRA); $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; cat "$H/SHA256SUMS"; } > "$O/arms.txt"
declare -A JAR=( [base]=bench-base.jar [wrapper]=bench-wrapper.jar [head]=bench-head.jar [panama]=bench-head.jar )
declare -A OPT=( [base]="" [wrapper]="" [head]="" [panama]="-Djvector.enable_native_vectorization=false" )
PERMS=("base wrapper head panama" "wrapper head panama base" "head panama base wrapper" "panama base wrapper head" "head wrapper base panama" "base panama wrapper head")
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
cur=; trap '[ -n "$cur" ] && docker kill "$cur" > /dev/null 2>&1; exit 143' TERM INT
run1() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.json" ] && [ -s "$f.meta" ] && return 0
  [ -s "$JARS/${JAR[$arm]}" ] || { echo "missing $JARS/${JAR[$arm]}" >&2; return 1; }
  night_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr); cur=nightq-jvcall-$arm-$k
  docker run --rm --name "$cur" --cpuset-cpus "$CPUS" -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$O:/o" -v "$JARS:/j:ro" "$JAVA_IMG" nice -n 10 \
    java -Xmx1g -jar /j/${JAR[$arm]} NativeDistanceBenchmark $JMH_EXTRA -rf json -rff /o/$arm.$k.json \
    -jvmArgs "-Xmx1g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED ${OPT[$arm]}" > "$O/$arm.$k.log" 2>&1; cur=
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm r$k done"; }
round() { local k=$1 arm; night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  for arm in ${PERMS[$((k % 6))]}; do run1 $arm $k || { night_release; rm -f "$O"/*.$k.json "$O"/*.$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; exit 75; }; done
  night_release; }
analyse() { python3 -I "$H/to_jsonl_jvcall.py" "$O" --clean > "$O/ab.txt"; sed -n 's/^MINCLEAN //p' "$O/ab.txt"; }
for k in $(seq 0 "$N"); do round $k; done
k=$((N + 1)); mc=$(analyse)
while [ "${mc:-0}" -lt 10 ] && [ "$k" -le "$MAX" ]; do round $k; k=$((k + 1)); mc=$(analyse); done
analyse > /dev/null; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | head -80; echo "MINCLEAN $mc"; echo ALLDONE
