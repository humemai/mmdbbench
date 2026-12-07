#!/usr/bin/env bash
# REMOVE WHEN: see GavWriteLoad.java. ab_gav.sh <shaA> <shaB> <mode> <stale> <wps> <secs> <rounds>: interleaved A/B (A,B then B,A ...) on cores 6-7,
# each run with ab_run.sh's sidecar (t0, t1, pkg_c at start, throttle_ms on cores 6-7) and its 65 C start gate; then to_jsonl.py + tools/ab.py --noise
# per figure. Output in ab/<A>-<B>-<mode>-s<stale>-<wps>/.
H=$(cd "$(dirname "$0")" && pwd); A=$1; B=$2; M=$3; ST=$4; W=$5; SEC=$6; N=$7; O=$H/ab/$A-$B-$M-s$ST-$W; mkdir -p "$O"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu6/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu7/thermal_throttle/core_throttle_total_time_ms) )); }
one() { local arm=$1 sha=$2 k=$3 f=$O/$1.$3; [ -s "$f.txt" ] && return 0
  python3 -I "$H/../../tools/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out, running anyway" >&2  # 2026-10-21: start only in a quiet window
  local g0=$SECONDS; while [ $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )) -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  local t0 p0 m0 D; t0=$(date +%s.%N); p0=$(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); m0=$(thr); D=$(mktemp -d ~/build-scratch/gavab-XXXX)
  docker run --rm ${ABNAME:+--name "$ABNAME-$arm-$k"} --cpuset-cpus 6-7 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$sha/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
    eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavWriteLoad.java /d/db $M $ST $SEC $W 2>&1 | grep -a -E "RESULT|Exception" > "$f.txt"
  rm -rf "${D:?}"; echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $M s$ST $W $arm $k done"; }
for k in $(seq 0 $N); do if [ $((k % 2)) = 0 ]; then one A $A $k; one B $B $k; else one B $B $k; one A $A $k; fi; done
python3 "$H/to_jsonl.py" "$O" && for j in "$O"/fig-*.jsonl; do echo "== $(basename $j .jsonl)"; python3 "$H/../../tools/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl | tail -3; done > "$O/ab.txt" 2>&1; grep -E "^==|VERDICT|median" "$O/ab.txt"
