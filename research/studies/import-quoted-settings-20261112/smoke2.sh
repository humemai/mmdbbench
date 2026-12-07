#!/usr/bin/env bash
# Smallest-scale smoke of the export extension (ADDENDUM-20261112.md), and the first compile of ExportProbe.java (the laptop guard keeps javac out of a
# session shell). On success it writes $W/smoke2.OK, which run2.sh insists on.
#   1. compile ExportProbe.java against the control's jars
#   2. run the one case `overwrite=true quoted=false` on fix JDK 25 and pre JDK 21
#   3. summarize.py smoke2: both outputs complete (PROBE first, DONE ran=1), one CASE line, one FILE line with a before and an after state; no verdict
# Cores 14,15, nice 19. Expected: about 1 minute.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common2.sh"
CPUS=${CPUS:-14,15}
need_libs
mkdir -p "$W/tmp" "$W/cls2"
rm -f "$W/smoke2.OK"
S=$HERE/smoke2
rm -rf "$S"; mkdir -p "$S"
compile_export
for spec in "fix 25" "pre 21"; do
  set -- $spec
  arm=$1; jdk=$2
  export_jvm "$arm" "$jdk" "$arm-jdk$jdk" "$S" --only "overwrite=true quoted=false"
done
"$UV" run --no-project --python 3.12 python "$HERE/summarize.py" smoke2 "$S"
date -Is > "$W/smoke2.OK"
echo "smoke2 ok"
