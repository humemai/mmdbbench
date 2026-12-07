#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# matrix2.sh (same as matrix.sh, tags ns-*, the log is written without fsync so the writers are not throttled by it: more contention; kill -9 keeps the page cache)  matrix.sh [RUNS=3] [JDK=25] [FLUSHES="default 1"] [WLS="doc graph graphg vec ts"] [THREADS="1 2 4"]: every combination RUNS times, one container at a time (cores 10-11). Appends to out/matrix.log. graphg = graph with an ASYNCHRONOUS Graph Analytical View.
S=$(cd "$(dirname "$0")" && pwd); R=${1:-3}; J=${2:-25}; FLS=${3:-"default 1"}; WLS=${4:-"doc graph graphg vec ts"}; THS=${5:-"1 2 4"}
for fl in $FLS; do for wl in $WLS; do for nt in $THS; do for r in $(seq 1 "$R"); do
  base=${wl%g}; [ "$wl" = graphg ] && base=graph; gav=none; [ "$wl" = graphg ] && gav=ASYNCHRONOUS
  tag=ns-$wl-t$nt-f$fl-r$r-j$J
  [ -s "$S/out/$tag.txt" ] && grep -q '^RESULT' "$S/out/$tag.txt" && continue
  CLS=cls2 LOGSYNC=0 GAV=$gav "$S/cycle.sh" $base $nt $fl $J $tag 6 20 >> "$S/out/matrix.log" 2>&1
done; done; done; done
echo "MATRIX2 DONE $(date)" >> "$S/out/matrix.log"
