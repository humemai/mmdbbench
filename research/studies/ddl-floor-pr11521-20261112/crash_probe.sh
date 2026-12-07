#!/usr/bin/env bash
# Crash probe of PR 11521: kill -9 a JVM at every fsync of a DDL burst (head and base, JDK 25 and 21), between statements and
# during close, reopen, CHECK DATABASE, and the same after a simulated power failure of schema.prev.json. Details: crash_probe.py.
# Cores 14,15, nice 19, -Xmx1g per JVM, one JVM at a time. Meant for the heavy-lane runner (a MEASURE 0 line). smoke.sh must have passed.
# JDK 25: every fsync index of one burst, 2 kills per statement boundary, 20 kills during close, 5 big-schema opens per kind.
# JDK 21: every third fsync index, the rest the same.
# Usage: bash crash_probe.sh [outdir]      (default raw-crash/ next to this script)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
OUT=${1:-$HERE/raw-crash}
CPUS=${CPUS:-14,15}
test -e "$W/smoke.OK" || { echo "smoke.OK missing: smoke.sh has not passed" >&2; exit 3; }
need_libs
mkdir -p "$OUT" "$W/cwd" "$W/tmp"
compile_all
{
  echo "date: $(date -Is)"; echo "uname: $(uname -a)"; echo "pinned cores: $CPUS"
  echo "mount of $W: $(findmnt -T "$W" -o SOURCE,FSTYPE,OPTIONS -n)"
  echo "strace: $(strace -V | head -1)"
  for arm in head base; do l=$(lib_of "$arm"); echo "arm $arm: $(grep -m1 '^commit' "$(dirname "$l")/BUILD-INFO.txt"); engine sha256 $(sha256sum "$l"/arcadedb-engine-*.jar | cut -c1-64)"; done
  echo "CrashProbe.java sha256: $(sha256sum "$HERE/CrashProbe.java" | cut -c1-64)  crash_probe.py sha256: $(sha256sum "$HERE/crash_probe.py" | cut -c1-64)"
} > "$OUT/env.txt" 2>&1
for jdk in 25 21; do
  home=$(jhome_of "$jdk")
  ks=1; if [ "$jdk" = 21 ]; then ks=3; fi
  for arm in head base; do
    echo "crash $arm jdk$jdk $(date -Is)" >> "$OUT/progress.txt"
    "$UV" run --no-project --python 3.12 python -I "$HERE/crash_probe.py" --arm "$arm" --lib "$(lib_of "$arm")" --jhome "$home" --jdk "$jdk" \
      --cls "$W/cls" --work "$W/crash-$arm-jdk$jdk" --out "$OUT" --cpus "$CPUS" --ksample "$ks" > "$OUT/$arm-jdk$jdk.log" 2>&1 \
      || echo "FAILED crash $arm jdk$jdk rc=$?" >> "$OUT/progress.txt"
  done
done
echo "done $(date -Is)" >> "$OUT/progress.txt"
"$UV" run --no-project --python 3.12 python -I "$HERE/summarize.py" crash "$OUT" > "$HERE/RESULTS-crash.md" 2> "$OUT/summarize.err" || echo "summarize failed, see $OUT/summarize.err" >> "$OUT/progress.txt"
