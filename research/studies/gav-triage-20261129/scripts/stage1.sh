#!/usr/bin/env bash
# gav triage 2026-11-29, one background chain, nothing in parallel:
#   1. build the engine jar of bb2b33a3cf (ExpandedVertexCache, #13098/#13099) and of its parent (same template library as the sweep's A and B)
#   2. time A (sweep old) against B (sweep new) in the four GavTriage modes with the earlier triage's confirm.sh (timed lock, gates, cores 6-7)
#   3. time parent against bb2b33a3cf in the two modes without a served view
# Every step stops the chain on failure.
set -euo pipefail
BS=$HOME/build-scratch; ME=$BS/gavtriage-scripts
REPOS=$HOME/repos/humemai/mmdbbench/.notes/bench/repros
CONFIRM=$REPOS/regr-confirm-7b587f73bf-20261129/confirm.sh
OUT=$REPOS/gav-triage-20261129
export TEMPLATE_LIB=$BS/jars-964f2838e1/arcadedb-lib
PARENT=888934239b; FIX=bb2b33a3cf
for s in "$PARENT" "$FIX"; do
  echo "$(date +%T) build $s"
  NEED_GB=7 JOB_MEM_GB=8 bash "$REPOS/../tools/quiet_build.sh" bash "$ME/build.sh" "$s"
done
A=A=$BS/tb-lib/0f3bb2238c/arcadedb-lib
B=B=$BS/tb-lib/7b587f73bf/arcadedb-lib
P=P=$BS/gavtriage-lib/$PARENT/arcadedb-lib
F=F=$BS/gavtriage-lib/$FIX/arcadedb-lib
for mode in late early stale noview; do
  echo "$(date +%T) == A/B $mode"
  PARGS=$mode bash "$CONFIRM" "$OUT/ab-$mode-jdk25" "$ME/GavTriage.java" 25 11 "$A" "$B"
done
: "$P" "$F"   # the parent/commit arms are timed by a later step, chosen from these results
echo "$(date +%T) STAGE1 DONE"
