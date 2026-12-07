#!/usr/bin/env bash
# REMOVE WHEN: the jvector native-call-overhead PR (JVECTOR-PR-DRAFT.md) is opened, merged or dropped.
# ab_jvector_call.sh: interleaved A/B of the NativeDistanceBenchmark JMH jar (squareL2 and dotProduct at 128, 768, 1536 dims, ns per distance call, lower is better).
# Arms (each a fresh JMH run, one fork, in a rotating order so every pair meets both orders equally; round 0 is the warm-up that ab.py drops):
#   base     jvector main 4f13ff4 (4.0.2 + docs), native Highway          jar: bench-base.jar
#   wrapper  commit 1 only (length read from the segment in hand)          jar: bench-wrapper.jar
#   head     commits 1+2 (array-backed storage + lazy view)                jar: bench-head.jar
#   panama   the head jar with -Djvector.enable_native_vectorization=false (the Panama path is unchanged by the patch, so any jar would do)
# Jars come from buildjars (see JVECTOR-PR-DRAFT.md, "How to build"): JARS=~/build-scratch/jvector-call-jars by default.
# Env: CORES=0-3 (mini P-cores; pick cores of ONE type, never mix; on the laptop use P 0-3), ROUNDS=12, MAXR=20, JAVA_IMG=eclipse-temurin:25-jdk, DRY=1 (1 round, short JMH, no gates), JMH_EXTRA="-f 1 -wi 3 -w 2s -i 5 -r 2s".
# Output in abj/ (abj-dry/ for DRY): <arm>.<round>.json (JMH result), <arm>.<round>.meta (t0,t1,pkg_c,throttle_ms); then fig-<bench>-<dim>-<a>-vs-<b>.jsonl and ab.py verdicts (via to_jsonl_jvcall.py --clean).
# Never run on the laptop's E-cores or cores 6-7 for a claim; the claim run belongs on mini P-cores. Resumable.
H=$(cd "$(dirname "$0")" && pwd); JARS=${JARS:-$HOME/build-scratch/jvector-call-jars}; CORES=${CORES:-0-3}; JAVA_IMG=${JAVA_IMG:-eclipse-temurin:25-jdk}
if [ -n "$DRY" ]; then O=$H/abj-dry; ROUNDS=1; MAXR=1; JMH_EXTRA=${JMH_EXTRA:-"-f 1 -wi 1 -w 1s -i 2 -r 1s"}; else O=$H/abj; ROUNDS=${ROUNDS:-12}; MAXR=${MAXR:-20}; JMH_EXTRA=${JMH_EXTRA:-"-f 1 -wi 3 -w 2s -i 5 -r 2s"}; fi
mkdir -p "$O"
declare -A JAR=( [base]=bench-base.jar [wrapper]=bench-wrapper.jar [head]=bench-head.jar [panama]=bench-head.jar )
declare -A OPT=( [base]="" [wrapper]="" [head]="" [panama]="-Djvector.enable_native_vectorization=false" )
PERMS=("base wrapper head panama" "wrapper head panama base" "head panama base wrapper" "panama base wrapper head" "head wrapper base panama" "base panama wrapper head")
temp() { for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type 2>/dev/null)" = x86_pkg_temp ] && { echo $(( $(cat $z/temp) / 1000 )); return; }; done; echo 0; }
thr() { local s=0 f; for f in /sys/devices/system/cpu/cpu*/thermal_throttle/core_throttle_total_time_ms; do s=$(( s + $(cat $f 2>/dev/null || echo 0) )); done; echo $s; }
run1() { local arm=$1 k=$2 f=$O/$arm.$k; [ -s "$f.json" ] && return 0
  [ -s "$JARS/${JAR[$arm]}" ] || { echo "missing $JARS/${JAR[$arm]}" >&2; return 1; }
  if [ -z "$DRY" ] && [ -f "$H/../../tools/quiet_gate.py" ]; then python3 -I "$H/../../tools/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2; fi
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  docker run --rm --name "jvcall-$arm-$k" --cpuset-cpus "$CORES" -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$O:/o" -v "$JARS:/j:ro" "$JAVA_IMG" nice -n 10 \
    java -Xmx1g -jar /j/${JAR[$arm]} NativeDistanceBenchmark $JMH_EXTRA -rf json -rff /o/$arm.$k.json \
    -jvmArgs "-Xmx1g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED ${OPT[$arm]}" > "$O/$arm.$k.log" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm r$k done"; }
round() { local k=$1 order; if [ -n "$DRY" ]; then order="base wrapper head panama"; else order=${PERMS[$((k % 6))]}; fi; for arm in $order; do run1 $arm $k; done; }
k=$([ -n "$DRY" ] && echo 1 || echo 0)
for ((; k<=ROUNDS; k++)); do round $k; done
while :; do res=$(python3 -I "$H/to_jsonl_jvcall.py" "$O" --clean); echo "$res"; mc=$(echo "$res" | sed -n 's/^MINCLEAN //p'); [ -n "$DRY" ] && break; [ "${mc:-0}" -ge 12 ] && break; [ $k -gt $MAXR ] && break; round $k; k=$((k+1)); done
echo AB-DONE > "$O/AB-DONE"
