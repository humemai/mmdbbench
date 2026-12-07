#!/usr/bin/env bash
# REMOVE WHEN: #10267 is verified on PR #10422's merge. ab_build_sha.sh NAME SHA_A SHA_B MODE N: copy of ab_build.sh with the arms as two builds in one mode:
# arms interleaved on P cores 2-3 (A,B then B,A ...), one fresh JVM per run (6M rows loaded, ONE index build in the arm's mode,
# IndexBuildModes.java), the 65 C gate on x86_pkg_temp (found by type) before every run, nothing else running; per run the build
# time and t0/t1/pkg_c/throttle go to ab/NAME.jsonl for tools/ab.py --noise. Round 0 is the warm-up.
set -u
H=$(cd "$(dirname "$0")" && pwd); NAME=$1; SA=$2; SB=$3; MODE=$4; N=$5; O=$H/ab; mkdir -p "$O"; J=$O/$NAME.jsonl
Z=$(grep -l "^x86_pkg_temp$" /sys/class/thermal/thermal_zone*/type | head -1); Z=${Z%/type}/temp
temp() { echo $(( $(cat "$Z") / 1000 )); }
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu2/thermal_throttle/core_throttle_count) + $(cat /sys/devices/system/cpu/cpu3/thermal_throttle/core_throttle_count) )); }
thrms() { echo $(( $(cat /sys/devices/system/cpu/cpu2/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu3/thermal_throttle/core_throttle_total_time_ms) )); }
one() { # one ARM_LETTER SHA ROUND
  local arm=$1 S=$2 k=$3 mode=$MODE D t0 p0 th0 tm0 ms
  while [ -n "$(docker ps -q)" ]; do sleep 30; done            # nothing else running: one job on the machine during a timed run
  local g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 900 ]; do sleep 5; done
  D=$HOME/build-scratch/ibm-ab; rm -rf "${D:?}"; mkdir -p "$D"
  t0=$(date +%s.%N); p0=$(temp); th0=$(thr); tm0=$(thrms)
  ms=$(timeout 1800 docker run --rm --cpuset-cpus 2-3 -m 8g --memory-swap 8g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp \
       -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" eclipse-temurin:25-jdk \
       java -Xmx5g -XX:+UseCompactObjectHeaders -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/IndexBuildModes.java /db/d 6000000 8 1 "$mode" 2>&1 \
       | grep -aoE "RESULT rep 1 mode $mode build_ms [0-9]+ .* ok" | grep -oE "build_ms [0-9]+" | grep -oE "[0-9]+")
  echo "{\"round\": $k, \"arm\": \"$arm\", \"mode\": \"$mode\", \"sha\": \"$S\", \"value\": ${ms:-null}, \"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle\": $(( $(thr) - th0 )), \"throttle_ms\": $(( $(thrms) - tm0 ))}" >> "$J"
  rm -rf "${D:?}"; echo "$(date +%T) $NAME round $k $arm $mode ${ms:-FAILED} ms pkg_c $p0"
}
for k in $(seq 0 "$N"); do
  if [ $((k % 2)) = 0 ]; then one A "$SA" "$k"; one B "$SB" "$k"; else one B "$SB" "$k"; one A "$SA" "$k"; fi
done
echo "AB-DONE $NAME"
