#!/usr/bin/env bash
# REMOVE WHEN: see GavOverlayCost.java. ab_within.sh <sha10> <mode> <k> <rounds>: repeated runs on cores 6-7 with ab_run.sh's sidecar
# (t0, t1, pkg_c, throttle on cores 6-7) and its 65 C start gate; to_jsonl.py pairs, per run, A = compacted and B = overlay (same JVM, same run).
H=$(cd "$(dirname "$0")" && pwd); S=$1; M=$2; K=$3; N=$4; O=$H/ab/$S-$M-$K; mkdir -p "$O"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu6/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu7/thermal_throttle/core_throttle_total_time_ms) )); }
for i in $(seq 0 $N); do f=$O/run.$i; [ -s "$f.txt" ] && continue
  g0=$SECONDS; while [ $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )) -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  t0=$(date +%s.%N); p0=$(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); m0=$(thr)
  D=$(mktemp -d ~/build-scratch/gavov-XXXX)
  docker run --rm --cpuset-cpus 6-7 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
    eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavOverlayCost.java /d/db $M $K 2>&1 | grep -a -E "^engine|RESULT" > "$f.txt"
  rm -rf "${D:?}"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) run $i done"
done
python3 "$H/to_jsonl.py" "$O" > "$O/rounds.jsonl" && python3 "$H/../../tools/ab.py" "$O/rounds.jsonl" --noise ~/build-scratch/laptop_noise.jsonl > "$O/ab.txt" 2>&1; tail -4 "$O/ab.txt"; echo AB-WITHIN-DONE
