#!/usr/bin/env bash
# Mini, detached. Waits for the JDK 25 build of the parent of the #11319 merge, then runs the filed repro (BinaryRerankCost.java, byte for
# byte from the issue body) once on it with the arguments of the issue: this builds the 100,000 x 1536 database that every later query
# run copies, so all engines read the same bytes. Cores 12-13, nice 19.
set -uo pipefail
D="$HOME/build-scratch/arcadedb-13096"; V="$D/v3"; S=/tmp/v3s
rm -f "$V/logs/GOLDEN_DONE"
jars="$V/jars/11298-before-jdk25"
for i in $(seq 1 270); do [ -f "$jars/arcadedb-engine-26.12.1-SNAPSHOT.jar" ] && break; sleep 10; done
[ -f "$jars/arcadedb-engine-26.12.1-SNAPSHOT.jar" ] || { echo "build did not finish in 45 min"; exit 3; }
case "$V/golden" in "$V"/golden) rm -rf "$V/golden" ;; *) exit 2 ;; esac
mkdir -p "$V/golden"
echo "golden start $(date -u +%FT%TZ)"
docker run --rm --name v3-golden --cpuset-cpus=12-13 --memory=12g -u "$(id -u):$(id -g)" -e HOME=/work/home \
  -v "$jars:/jars:ro" -v "$S:/v:ro" -v "$V/golden:/golden" -v "$D/home:/work/home" -w /golden \
  --entrypoint bash eclipse-temurin:25-jdk -c "java -version 2>&1; nice -n 19 java -Xmx5g --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED --class-path '/jars/*' /v/BinaryRerankCost.java n=100000 dims=1536 q=1000 k=10 ef=20 rerank=10 warm=5 passes=5 seed=42 dir=/golden" \
  > "$V/logs/golden-run.txt" 2>&1
echo "golden rc=$? end $(date -u +%FT%TZ)"
du -sh "$V/golden"; ls "$V/golden/binary-rerank-cost" | head -20
touch "$V/logs/GOLDEN_DONE"
