#!/usr/bin/env bash
# REMOVE WHEN: the native-chunk-gc study (README in this folder) is finished.
# run_one.sh BACKEND WORKLOAD CHUNK REP CPUS: ONE fresh, UNTIMED process with GC logging; full output to $RAWDIR (default raw/)/<backend>.<workload>.<chunk>.r<rep>.gclog (gzipped after the run), a .meta line beside it.
#   BACKEND native (published wheel, isolate args) | jvm (JVM wheel through uv, JPype). Heap = the laptop's real defaults written as explicit flags (quiet_build's systemd scope makes GraalVM and the JVM read its
#   MemoryMax as the machine's RAM): native -Xmx = 80% of RAM, JVM -Xmx = 50% of RAM and -Xms = RAM/64; no -Xms for native (initial heap 128 MB, eden 48 MB).
set -u
H=$(cd "$(dirname "$0")" && pwd); BE=$1; WL=$2; CH=$3; REP=$4; CPUS=$5
X=$H/../native-xms-ab-laptop-20261023; . "$X/env.sh"   # WHEEL, WANT_SHA, NAT, PY, JVM_PKG
export BENCH_WORK=${CHUNK_WORK:-$HOME/build-scratch/native-chunk-gc-work}/db.$BE.$WL.$CH.$REP
M50=$(awk '/MemTotal/{print int($2/2048)}' /proc/meminfo); M80=$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo); MS64=$(awk '/MemTotal/{print int($2/65536)}' /proc/meminfo)
name=$BE.$WL.$CH.r$REP; RAW=${RAWDIR:-$H/raw}; log=$RAW/$name.gclog; mkdir -p "$RAW" "$BENCH_WORK"; s=$(date +%s.%N); l0=$(cut -d' ' -f1 /proc/loadavg)
if [ "$BE" = native ]; then
  env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx${M80}m -XX:+PrintGC -XX:+VerboseGC" PYTHONPATH="$NAT" \
    taskset -c "$CPUS" nice -n 0 "$PY" "$H/chunk_probe.py" "$WL" "$CH" > "$log" 2>&1 < /dev/null
else
  env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS ARCADEDB_BACKEND=jpype ARCADEDB_JVM_ARGS="-Xmx${M50}m -Xms${MS64}m -Xlog:gc" UV_OFFLINE=1 \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with "$JVM_PKG" python "$H/chunk_probe.py" "$WL" "$CH" > "$log" 2>&1 < /dev/null
fi
rc=$?; e=$(date +%s.%N)
printf '{"name":"%s","rc":%s,"proc_wall_s":%s,"cpus":"%s","load_start":%s,"load_end":%s,"ok":%s}\n' "$name" "$rc" "$(python3 -c "print(round($e-$s,2))")" "$CPUS" "$l0" "$(cut -d' ' -f1 /proc/loadavg)" \
  "$(grep -a -q "^CHECK ok $WL" "$log" && echo true || echo false)" > "$RAW/$name.meta"
rm -rf "$BENCH_WORK"; gzip -f "$log"
