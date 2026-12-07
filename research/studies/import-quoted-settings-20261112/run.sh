#!/usr/bin/env bash
# Probe.java against the engine jars of the merge commit of PR 11441 (fix, 4dc44565cf) and its parent (pre, 6b40050f7d), JDK 25 and JDK 21,
# cores 14,15, nice 19: JVMS fresh JVMs per arm and JDK (default 3; arms alternate from one JVM index to the next), every case of the probe in each.
# The result is a set of answers (ok or the error text), not a time, so there is nothing to compare by eye: summarize.py evaluates the pass rule
# written in README.md (decided before any run) and writes RESULTS.md. Meant to be started by the heavy-lane runner (a MEASURE 0 line), never from a
# session shell. smoke.sh must have passed.
# Usage: bash run.sh [outdir]      (default raw/ next to this script)
# Exit: 0 when the evaluation is complete (PASS or FAIL), 2 when a run is missing or the harness control failed, 3 while smoke.OK is missing.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
OUT=${1:-$HERE/raw}
CPUS=${CPUS:-14,15}
JVMS=${JVMS:-3}
test -e "$W/smoke.OK" || { echo "smoke.OK missing: smoke.sh has not passed" >&2; exit 3; }
need_libs
mkdir -p "$OUT" "$W/tmp" "$W/cls"

{
  echo "date: $(date -Is)"
  echo "uname: $(uname -a)"
  echo "cpu: $(lscpu | grep 'Model name' | sed 's/.*: *//')"
  echo "pinned cores: $CPUS   JVMS: $JVMS"
  echo "jdk25 release:"; grep -E 'IMPLEMENTOR=|JAVA_RUNTIME_VERSION=' "$JDK25/release"
  echo "jdk21 release:"; grep -E 'IMPLEMENTOR=|JAVA_RUNTIME_VERSION=' "$JDK21/release"
  for arm in fix pre; do
    l=$(lib_of "$arm")
    echo "arm $arm: $(grep -m1 '^commit' "$(dirname "$l")/BUILD-INFO.txt")"
    echo "arm $arm engine jar sha256: $(sha256sum "$l"/arcadedb-engine-*.jar)"
    echo "arm $arm integration jar sha256: $(sha256sum "$l"/arcadedb-integration-*.jar)"
    echo "arm $arm engine jar buildNumber: $(unzip -p "$(ls "$l"/arcadedb-engine-*.jar | head -1)" com/arcadedb/arcadedb.properties | grep buildNumber || echo none)"
  done
  echo "Probe.java sha256: $(sha256sum "$HERE/Probe.java")"
  echo "load: $(cat /proc/loadavg)"
} > "$OUT/env.txt" 2>&1

compile_all

for k in $(seq 1 "$JVMS"); do
  if [ $((k % 2)) -eq 1 ]; then arms="pre fix"; else arms="fix pre"; fi
  for jdk in 25 21; do
    for arm in $arms; do
      name="$arm-jdk$jdk-jvm$k"
      echo "run $name $(date -Is)" >> "$OUT/progress.txt"
      probe_jvm "$arm" "$jdk" "$name" "$OUT" || echo "FAILED run $name rc=$?" >> "$OUT/progress.txt"
    done
  done
done

"$UV" run --no-project --python 3.12 python "$HERE/summarize.py" run "$OUT" --write "$HERE/RESULTS.md"
