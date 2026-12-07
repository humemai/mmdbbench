#!/usr/bin/env bash
# REMOVE WHEN: the crash matrix on main ea180479d7 (after #10260's WAL files on demand) is read. matrix-sha.sh SHA10 [RUNS=2] [JDK=25]:
# matrix.sh's combinations with LIB=jars-SHA10 and tags prefixed with the sha, one container at a time (cores 10-11). Appends to out/matrix-SHA10.log.
S=$(cd "$(dirname "$0")" && pwd); SHA=$1; R=${2:-2}; J=${3:-25}; export LIB=$HOME/build-scratch/jars-$SHA/arcadedb-lib
for fl in default 1; do for wl in doc graph graphg vec ts; do for nt in 1 2 4; do for r in $(seq 1 "$R"); do
  base=${wl%g}; [ "$wl" = graphg ] && base=graph; gav=none; [ "$wl" = graphg ] && gav=ASYNCHRONOUS
  tag=$SHA-$wl-t$nt-f$fl-r$r-j$J
  [ -s "$S/out/$tag.txt" ] && grep -q '^RESULT' "$S/out/$tag.txt" && continue
  GAV=$gav "$S/cycle.sh" $base $nt $fl $J $tag 6 20 >> "$S/out/matrix-$SHA.log" 2>&1
done; done; done; done
echo "MATRIX DONE $(date)" >> "$S/out/matrix-$SHA.log"
