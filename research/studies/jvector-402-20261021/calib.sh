#!/usr/bin/env bash
# REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
# usage: calib.sh "768 60000" "1536 30000" (dim n pairs)
# calib.sh: SIZING ONLY (not a measurement): one JvHD run per dim x arm on cores 12,13 (shared with other jobs) to check that JvHD runs and roughly how long a run takes. Output calib/.
H=$(cd "$(dirname "$0")" && pwd); O=$H/calib; mkdir -p "$O" ~/build-scratch/jv402-prof; LIB=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib
[ $# -gt 0 ] || set -- "768 90000" "1536 50000"; for spec in "$@"; do read -r DIM NN <<< "$spec"; for arm in ${ARMS:-u402off u402}; do
  opt=""; [ $arm = u402off ] && opt="-Djvector.enable_native_vectorization=false"; W=$(mktemp -d ~/build-scratch/jv402-prof/XXXX); s=$SECONDS
  docker run --rm --name jv402cal-$DIM-$arm --cpuset-cpus 12,13 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$W:/d" -v $LIB:/al:ro -v "$H:/src:ro" eclipse-temurin:25-jdk nice -n 10 \
    java -Xmx2g -XX:+UseCompactObjectHeaders $opt --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*' /src/JvHD.java /d/db $DIM $NN 2>&1 | grep -a -o -E "RESULT .*|xception.*|rror.*" > $O/$DIM-$arm.txt
  echo "wall_s=$((SECONDS - s))" >> $O/$DIM-$arm.txt; rm -rf "${W:?}"; done; done; echo CALDONE > $O/CALDONE
