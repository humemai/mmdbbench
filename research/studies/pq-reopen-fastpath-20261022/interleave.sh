#!/usr/bin/env bash
# interleave.sh: the 1M reopen probes of measure.sh again, but the five arms alternate inside each of 5 rounds (order rotated per round), so a drift of
# the shared laptop's load hits every arm alike. Untimed laptop probe, not ab.py. ilbase = baseline engine jars, ilfix = fixed engine jars.
set -u
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-reopen-fastpath-20261022; W=$N/work
BASE=$HOME/build-scratch/jars-564fcc964f/arcadedb-lib; FIX=$W/after-lib
JOPTS="-Xmx8g -XX:+UseG1GC --add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
ARMS=("ilbase $BASE PRODUCT PRODUCT-before" "ilfix $FIX PRODUCT PRODUCT-after" "ilfix $FIX PRODUCT PRODUCT-before" "ilfix $FIX NONE NONE-before" "ilbase $BASE NONE NONE-before")
for a in "${ARMS[@]}"; do set -- $a; rm -rf "$W/il-$4-$1"; cp -a "$W/db-$4" "$W/il-$4-$1"; done
echo "== $(date +%T) interleave start"
for r in 1 2 3 4 5; do
  for k in 0 1 2 3 4; do
    set -- ${ARMS[$(( (k + r) % 5 ))]}
    java $JOPTS -cp "$2/*" $N/PqReopenProbe.java reopen "$3" "$W/il-$4-$1" 0 > "$W/reopen-$4-$1-$r.log" 2>&1
    echo "== $(date +%T) round $r $4 $1: $(grep -h '^PROBE' "$W/reopen-$4-$1-$r.log" | cut -c1-200)"
  done
done
for a in "${ARMS[@]}"; do set -- $a; rm -rf "$W/il-$4-$1"; done
echo "== $(date +%T) interleave DONE"
