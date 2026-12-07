#!/usr/bin/env bash
# REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
# run.sh: Jv402 on ArcadeDB 7691ae7571 libs with jvector 4.0.1 vs 4.0.2 (Highway default) vs 4.0.2 (native off). JDK 25, cores 12,13, 2g heap.
S=$(cd "$(dirname "$0")" && pwd); N=${N:-100000}; mkdir -p "$S/out" ~/build-scratch/jv402-work
cleanup() { for c in $(docker ps -q --filter name=jv402-); do docker stop "$c" >/dev/null; done; }
trap cleanup EXIT INT TERM
waitmem() { while [ "$(free -m | awk '/Mem:/{print $7}')" -lt 6144 ]; do echo "waiting for memory"; sleep 30; done; }
declare -A LIB=( [u401]=$HOME/build-scratch/jars-7691ae7571/arcadedb-lib [u402]=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib [u402off]=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib )
declare -A OPT=( [u401]="" [u402]="" [u402off]="-Djvector.enable_native_vectorization=false" )
OUT=${OUT:-$S/out}; mkdir -p "$OUT"; for q in ${QS:-NONE INT8}; do
  for arm in ${ARMS:-u401 u402 u402off}; do
    tag=$q.$arm; W=~/build-scratch/jv402-work/$tag; rm -rf $W; mkdir -p $W; waitmem
    docker run --rm --name jv402-$tag --cpuset-cpus 12,13 -m 3g --user $(id -u):$(id -g) -w /db -e HOME=/tmp -v ${LIB[$arm]}:/al:ro -v $S:/src:ro \
      -v $HOME/bench-data/dense1m:/data/dense1m:ro -v $W:/db --entrypoint nice eclipse-temurin:25-jdk -n 10 java -Xmx2g -XX:+UseCompactObjectHeaders ${OPT[$arm]} \
      --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*' /src/Jv402.java /db $q $N > $OUT/$tag.txt 2> $OUT/$tag.err
    rm -rf $W
  done
done
echo ALLDONE > $OUT/ALLDONE
