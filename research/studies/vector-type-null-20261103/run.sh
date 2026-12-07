#!/usr/bin/env bash
# run.sh: VectorTypeNull on JDK 21 and 25 against CI-built engine jars of SHA (default: upstream main caf46eb7fc). Output ~/build-scratch/vector-type-null/<sha10>-jdkN.log
# Usage: SHA=<full sha> [CPUS=8,9] [JDKS="21 25"] ./run.sh. Jars: ~/build-scratch/jars-<sha10>/arcadedb-lib (BUILD-INFO.txt must hold the SHA).
set -u
H=$(cd "$(dirname "$0")" && pwd); SHA=${SHA:-caf46eb7fcf34a7faaa69670a1972dc32ae91060}; J=$HOME/build-scratch/jars-${SHA:0:10}; O=$HOME/build-scratch/vector-type-null; CPUS=${CPUS:-8,9}
for c in ${CPUS//,/ }; do case $c in 0|1|2|3|6|7) echo "CPUS=$CPUS: never cores 0-3 or 6,7" >&2; exit 4;; esac; done
grep -q "$SHA" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $SHA" >&2; exit 1; }
mkdir -p "$O" || exit 1; rc=0
for jdk in ${JDKS:-21 25}; do
  L=$O/${SHA:0:10}-jdk$jdk.log
  timeout 900 docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 2g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${jdk}-jdk" \
    bash -c "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/VectorTypeNull.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' VectorTypeNull /tmp/db" > "$L" 2>&1
  jrc=$?
  echo "== jdk $jdk (exit $jrc)"
  grep -aE "^(engine|CHECK|RESULT) " "$L" || { echo "no result line in $L"; tail -n 20 "$L"; rc=1; }
  grep -aq "^CHECK " "$L" && [ "$jrc" = 0 ] || rc=1
done
exit $rc
