#!/usr/bin/env bash
# matrix.sh LIBDIR JDK TAG [short] : 3 similarities x 3 shapes (short: 2 shapes), sequential, cores 6-7. Writes out/TAG-*.txt and out/TAG.done.
L=$1; JDK=$2; TAG=$3; SHORT=$4; D=$(cd "$(dirname "$0")" && pwd)
for SIM in COSINE EUCLIDEAN DOT_PRODUCT; do
  "$D/run.sh" "$L" "$JDK" "$TAG-$SIM-d8-n2000" "$SIM" 8 2000 11 1
  [ -z "$SHORT" ] && "$D/run.sh" "$L" "$JDK" "$TAG-$SIM-d32-n10000-b4-graphvec" "$SIM" 32 10000 12 4 ', "storeVectorsInGraph": true'
  "$D/run.sh" "$L" "$JDK" "$TAG-$SIM-d64-n20000-vertex" "$SIM" 64 20000 13 1 '' vertex
done
echo done > "$D/out/$TAG.done"
