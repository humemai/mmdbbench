#!/usr/bin/env bash
# REMOVE WHEN: the export-profile-20261112 study is folded into DECISIONS / OPEN-ITEMS or dropped.
# usage: smoke.sh   The 10,000-vertex smoke of both wheels (the queue runs this; the marker exprof-smoke-10k.done gates the 100,000 lines).
# Writes ~/build-scratch/export-profile-20261112/smoke.OK only when report.py --check passes on both outputs. Output dirs: out-smoke-jvm, out-smoke-native (cleared first).
set -u
H=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/export-profile-20261112; mkdir -p "$W"; rm -f "$W/smoke.OK"
for w in jvm native; do
  O=$H/out-smoke-$w; case $O in "$H"/out-smoke-*) rm -rf "$O" ;; *) exit 2 ;; esac
  if [ $w = jvm ]; then HEAP=2g bash "$H/run_all.sh" jvm 10000 "$O"; else bash "$H/run_all.sh" native 10000 "$O"; fi
  echo "smoke $w rc=$?"
done
JFR=$BUILD_SCRATCH/exact-scan-micro-20261106/jdk25/bin/jfr
uv run --no-project --python 3.12 python -I "$H/report.py" --check --jfr-bin "$JFR" "$H/out-smoke-jvm" "$H/out-smoke-native" && touch "$W/smoke.OK" && echo "smoke.OK written"
