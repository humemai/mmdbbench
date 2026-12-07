#!/usr/bin/env bash
# Smallest-scale smoke of the RE-VERIFICATION of ArcadeData/arcadedb PR 11524 (second head), and the first compile of ExportProbe.java (the laptop guard keeps javac
# out of a session shell). On success it writes $W/smoke.OK, which run.sh insists on.
#   1. compile ExportProbe.java against the base jars
#   2. run three cases (E02-ow-true: a second export to an existing file; A03-api-no-settings: the Java API; L09-rec-space: the new rid placeholders @ANN@ and @BOB@
#      and the list parsing) on head JDK 25, base JDK 25 and head JDK 21
#   3. summarize.py smoke: every output complete (PROBE first, DONE ran=3), a CASE and a STATE line per case, the first file of E02 reads as the seven
#      names of the fixture; no verdict is read here
# Cores 14,15, nice 19. Expected: about 2 minutes.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
CPUS=${CPUS:-14,15}
need_libs
mkdir -p "$W/tmp" "$W/cls"
rm -f "$W/smoke.OK"
S=$HERE/smoke
rm -rf "$S"; mkdir -p "$S"
compile_all
for spec in "head 25" "base 25" "head 21"; do
  set -- $spec
  arm=$1; jdk=$2
  export_jvm "$arm" "$jdk" "$arm-jdk$jdk" "$S" --only "E02,A03,L09"
done
"$UV" run --no-project --python 3.12 python "$HERE/summarize.py" smoke "$S"
date -Is > "$W/smoke.OK"
echo "smoke ok"
