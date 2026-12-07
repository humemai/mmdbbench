#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# matrix3.sh TAGP RUNS JDK "FLUSHES" "WLS" "THREADS"   env: XJ (extra JVM flags), LOGSYNC (default 0), CLS (default cls3), KMIN/KMAX
# Like matrix.sh with a tag prefix and extra JVM flags (e.g. XJ="-Darcadedb.graph.supernodeThreshold=300 -Darcadedb.graph.supernodeStripes=4"). Appends to out/matrix.log.
S=$(cd "$(dirname "$0")" && pwd); P=$1; R=$2; J=$3; FLS=$4; WLS=$5; THS=$6
for fl in $FLS; do for wl in $WLS; do for nt in $THS; do for r in $(seq 1 "$R"); do
  base=${wl%g}; [ "$wl" = graphg ] && base=graph; gav=none; [ "$wl" = graphg ] && gav=ASYNCHRONOUS
  tag=$P-$wl-t$nt-f$fl-r$r-j$J
  [ -s "$S/out/$tag.txt" ] && grep -q '^RESULT' "$S/out/$tag.txt" && continue
  BIG=${BIG:-1} VINS=${VINS:-0.6} XJ="${XJ:-}" CLS=${CLS:-cls3} LOGSYNC=${LOGSYNC:-0} GAV=$gav "$S/cycle.sh" $base $nt $fl $J $tag ${KMIN:-8} ${KMAX:-20} >> "$S/out/matrix.log" 2>&1
done; done; done; done
echo "MATRIX3 $P DONE $(date)" >> "$S/out/matrix.log"
