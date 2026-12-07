#!/usr/bin/env bash
# DdlFloor (copy of repros/ddl-floor-20261111 with a wall-clock MARK and a `reopen` variant) against the engine jars of PR 11521:
# the head (af4a15c26c) and its merge base (77dc93d5b3), JDK 25 and JDK 21, same disk, cores 8-11 (as ddl-floor-26111), nice 19.
#   JVMS fresh JVMs per arm and JDK (default 5; each: 6 variants x 10 fresh databases, the fsync micro, the 100k-row index build),
#   arms alternate head/base from one JVM index to the next, so a drift of the machine lands on both
#   + one strace run per arm and JDK (fsync / rename calls, with -ttt, joined to the statements by summarize.py).
# Meant to be started by the heavy-lane runner (a MEASURE 0 line), never from a session shell. smoke.sh must have passed.
# Usage: bash run.sh [outdir]      (default raw/ next to this script)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
OUT=${1:-$HERE/raw}
CPUS=${CPUS:-8-11}
JVMS=${JVMS:-5}
REPS=${REPS:-10}
BIG=${BIG:-100000}
test -e "$W/smoke.OK" || { echo "smoke.OK missing: smoke.sh has not passed" >&2; exit 3; }
need_libs
mkdir -p "$OUT" "$W/db" "$W/tmp" "$W/cwd" "$W/cls"

{
  echo "date: $(date -Is)"
  echo "uname: $(uname -a)"
  echo "cpu: $(lscpu | grep 'Model name' | sed 's/.*: *//')"
  echo "governor: $(cat /sys/devices/system/cpu/cpu8/cpufreq/scaling_governor 2> /dev/null || echo unknown)"
  echo "pinned cores: $CPUS"
  echo "disk stack:"; lsblk -o NAME,TYPE,FSTYPE,SIZE,MOUNTPOINT | grep -v -E 'loop|squashfs' || true
  echo "mount of $W/db: $(findmnt -T "$W/db" -o SOURCE,FSTYPE,OPTIONS -n)"
  echo "jdk25 release:"; grep -E 'IMPLEMENTOR=|JAVA_RUNTIME_VERSION=' "$JDK25/release"
  echo "jdk21 release:"; grep -E 'IMPLEMENTOR=|JAVA_RUNTIME_VERSION=' "$JDK21/release"
  for arm in head base; do
    l=$(lib_of "$arm")
    echo "arm $arm: $(grep -m1 '^commit' "$(dirname "$l")/BUILD-INFO.txt")"
    echo "arm $arm engine jar sha256: $(sha256sum "$l"/arcadedb-engine-*.jar)"
    echo "arm $arm engine jar buildNumber: $(unzip -p "$(ls "$l"/arcadedb-engine-*.jar | head -1)" com/arcadedb/arcadedb.properties | grep buildNumber || echo none)"
  done
  echo "DdlFloor.java sha256: $(sha256sum "$HERE/DdlFloor.java")"
  echo "swappiness: $(cat /proc/sys/vm/swappiness)  dirty_ratio: $(cat /proc/sys/vm/dirty_ratio)"
  echo "load: $(cat /proc/loadavg)"
  echo "busiest processes at start:"; ps -eo pid,psr,pcpu,args --sort=-pcpu | head -6 | cut -c1-160
} > "$OUT/env.txt" 2>&1

compile_all
cd "$W/cwd"

for k in $(seq 1 "$JVMS"); do
  if [ $((k % 2)) -eq 1 ]; then arms="base head"; else arms="head base"; fi
  for jdk in 25 21; do
    home=$(jhome_of "$jdk"); jflags "$home" "jdk$jdk" 2g
    for arm in $arms; do
      lib=$(lib_of "$arm")
      echo "run $arm jdk$jdk jvm$k $(date -Is)" >> "$OUT/progress.txt"
      rm -rf "${W:?}/db/"*
      timeout 300 nice -n 19 taskset -c "$CPUS" "$home/bin/java" "${FL[@]}" -cp "$lib/*:$W/cls" DdlFloor \
        --label "$arm-jdk$jdk" --jvm "$k" --dir "$W/db" --reps "$REPS" --big "$BIG" \
        > "$OUT/$arm-jdk$jdk-jvm$k.out" 2> "$OUT/$arm-jdk$jdk-jvm$k.err" \
        || echo "FAILED run $arm jdk$jdk jvm$k rc=$?" >> "$OUT/progress.txt"
    done
  done
done

# fsync and rename calls per statement: one strace run per arm and JDK, 2 repetitions of perstmt and reopen, with microsecond time stamps
if command -v strace > /dev/null 2>&1; then
  for jdk in 25 21; do
    home=$(jhome_of "$jdk"); jflags "$home" "jdk$jdk" 2g
    for arm in head base; do
      lib=$(lib_of "$arm")
      echo "strace $arm jdk$jdk $(date -Is)" >> "$OUT/progress.txt"
      rm -rf "${W:?}/db/"*
      timeout 400 nice -n 19 taskset -c "$CPUS" strace -f -y -ttt -e trace=fsync,fdatasync,rename,renameat,renameat2 -o "$OUT/strace-$arm-jdk$jdk.txt" \
        "$home/bin/java" "${FL[@]}" -cp "$lib/*:$W/cls" DdlFloor --label "$arm-jdk$jdk" --jvm 0 --dir "$W/db" \
        --reps 2 --mark --big 0 --variants perstmt,reopen > "$OUT/strace-$arm-jdk$jdk.out" 2> "$OUT/strace-$arm-jdk$jdk.err" \
        || echo "FAILED strace $arm jdk$jdk rc=$?" >> "$OUT/progress.txt"
    done
  done
else
  echo "no strace" >> "$OUT/progress.txt"
fi

rm -rf "${W:?}/db/"*
echo "done $(date -Is)" >> "$OUT/progress.txt"
"$UV" run --no-project --python 3.12 python -I "$HERE/summarize.py" ddl "$OUT" > "$HERE/RESULTS-ddl.md" 2> "$OUT/summarize.err" || echo "summarize failed, see $OUT/summarize.err" >> "$OUT/progress.txt"
