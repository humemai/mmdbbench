#!/usr/bin/env bash
# Smallest-scale smoke of the verification of ArcadeData/arcadedb#11367, and the first compile of Probe.java (the laptop guard keeps javac out of a
# session shell). On success it writes $W/smoke.OK, which run.sh insists on.
#   1. compile Probe.java against the control's jars
#   2. run the two cases `parallel quoted=true` (the form of the PR test and the form of the issue) on: fix JDK 25, pre JDK 25, fix JDK 21
#   3. summarize.py smoke: every output complete (PROBE first, DONE ran=2), the arm identity present; no verdict is read here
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
for spec in "fix 25" "pre 25" "fix 21"; do
  set -- $spec
  arm=$1; jdk=$2
  probe_jvm "$arm" "$jdk" "$arm-jdk$jdk" "$S" --only "parallel quoted=true"
done
"$UV" run --no-project --python 3.12 python "$HERE/summarize.py" smoke "$S"
date -Is > "$W/smoke.OK"
echo "smoke ok"
