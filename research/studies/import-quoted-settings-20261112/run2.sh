#!/usr/bin/env bash
# ExportProbe.java (the export extension, ADDENDUM-20261112.md) against the engine jars of the merge commit of PR 11441 (fix, 4dc44565cf) and its parent
# (pre, 6b40050f7d), JDK 25 and JDK 21, cores 14,15, nice 19: JVMS fresh JVMs per arm and JDK (default 2; arms alternate), every case in each.
# The result is a set of answers and file states, not a time: summarize.py export evaluates the labelling rule written in the addendum before any run
# and writes RESULTS-export.md. Meant to be started by the heavy-lane runner (a MEASURE 0 line), never from a session shell. smoke2.sh must have passed.
# Usage: bash run2.sh [outdir]      (default raw2/ next to this script)
# Exit: 0 when the report is complete and its controls hold, 2 when a run is missing or a control failed, 3 while smoke2.OK is missing.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common2.sh"
OUT=${1:-$HERE/raw2}
CPUS=${CPUS:-14,15}
JVMS=${JVMS:-2}
test -e "$W/smoke2.OK" || { echo "smoke2.OK missing: smoke2.sh has not passed" >&2; exit 3; }
need_libs
mkdir -p "$OUT" "$W/tmp" "$W/cls2"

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
  done
  echo "ExportProbe.java sha256: $(sha256sum "$HERE/ExportProbe.java")"
  echo "load: $(cat /proc/loadavg)"
} > "$OUT/env.txt" 2>&1

compile_export

for k in $(seq 1 "$JVMS"); do
  if [ $((k % 2)) -eq 1 ]; then arms="pre fix"; else arms="fix pre"; fi
  for jdk in 25 21; do
    for arm in $arms; do
      name="$arm-jdk$jdk-jvm$k"
      echo "run $name $(date -Is)" >> "$OUT/progress.txt"
      export_jvm "$arm" "$jdk" "$name" "$OUT" || echo "FAILED run $name rc=$?" >> "$OUT/progress.txt"
    done
  done
done

"$UV" run --no-project --python 3.12 python "$HERE/summarize.py" export "$OUT" --write "$HERE/RESULTS-export.md"
