#!/usr/bin/env bash
# edgeall.sh : waits for out/chain.done, then runs the edge-only section (N=0) for 3 similarities on the 4 build/JDK pairs, sequential, cores 6-7
D=$(cd "$(dirname "$0")" && pwd); M=~/build-scratch/jars-a759246daa/arcadedb-lib; R=~/build-scratch/jars-e5040d0339/arcadedb-lib
until [ -f "$D/out/chain.done" ]; do sleep 15; done
for cfg in "$M 25 m25" "$M 21 m21" "$R 25 r25" "$R 21 r21"; do set -- $cfg
  for SIM in COSINE EUCLIDEAN DOT_PRODUCT; do "$D/run.sh" "$1" "$2" "edge-$3-$SIM" "$SIM" 8 0 1; done
done
echo done > "$D/out/edgeall.done"
