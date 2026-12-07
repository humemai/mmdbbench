#!/usr/bin/env bash
# REMOVE WHEN: the native-chunk-gc study is finished. Tiny-scale smoke of run_one.sh (all four wheel x workload combinations), run through quiet_build.
H=$(cd "$(dirname "$0")" && pwd); export CHUNK_ND=30000 CHUNK_NV=6000 CHUNK_NE=15000 RAWDIR=$H/smoke
for be in native jvm; do for wl in docs graph; do ch=2000; [ "$wl" = graph ] && ch=2000; "$H/run_one.sh" $be $wl $ch 1 8,9; done; done
ls "$RAWDIR"; for f in "$RAWDIR"/*.meta; do cat "$f"; done
