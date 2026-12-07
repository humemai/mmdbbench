#!/usr/bin/env bash
# ExportProbe.java against the engine jars of ArcadeData/arcadedb PR 11524 (head efcc70af2b, see common.sh; re-verification, README.md) and its base (7008b6663e), JDK 25 and
# JDK 21, cores 14,15, nice 19: JVMS fresh JVMs per arm and JDK (default 2; arms alternate), every case of the probe in each.
# The result is a set of answers and file states, not a time: summarize.py run evaluates the pass rule written in README.md BEFORE any run and writes
# RESULTS.md. Meant to be started by the heavy-lane runner (a MEASURE 0 line), never from a session shell. smoke.sh must have passed.
# Usage: bash run.sh [outdir]      (default raw/ next to this script)
# Exit: 0 when the evaluation is complete (S and C decided, controls hold), 2 when a run is missing or a control failed, 3 while smoke.OK is missing.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
OUT=${1:-$HERE/raw}
CPUS=${CPUS:-14,15}
JVMS=${JVMS:-2}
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
  for arm in head base; do
    l=$(lib_of "$arm")
    echo "arm $arm: $(grep -m1 '^commit' "$(dirname "$l")/BUILD-INFO.txt")"
    echo "arm $arm engine jar sha256: $(sha256sum "$l"/arcadedb-engine-*.jar)"
    echo "arm $arm integration jar sha256: $(sha256sum "$l"/arcadedb-integration-*.jar)"
    echo "arm $arm gremlin jar sha256: $(sha256sum "$l"/arcadedb-gremlin-*.jar)"
  done
  echo "ExportProbe.java sha256: $(sha256sum "$HERE/ExportProbe.java")"
  echo "load: $(cat /proc/loadavg)"
} > "$OUT/env.txt" 2>&1

compile_all

for k in $(seq 1 "$JVMS"); do
  if [ $((k % 2)) -eq 1 ]; then arms="base head"; else arms="head base"; fi
  for jdk in 25 21; do
    for arm in $arms; do
      name="$arm-jdk$jdk-jvm$k"
      echo "run $name $(date -Is)" >> "$OUT/progress.txt"
      export_jvm "$arm" "$jdk" "$name" "$OUT" || echo "FAILED run $name rc=$?" >> "$OUT/progress.txt"
    done
  done
done

"$UV" run --no-project --python 3.12 python "$HERE/summarize.py" run "$OUT" --write "$HERE/RESULTS.md"
