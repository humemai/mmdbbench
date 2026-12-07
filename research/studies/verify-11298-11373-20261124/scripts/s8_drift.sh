#!/usr/bin/env bash
# Mini, detached. Drift11298 on JDK 25 and JDK 21 with the engine before the #11319 merge and with the build 7c6271896839, one fresh copy
# of the golden database per run, cores 12-13 only, nice 19.
set -uo pipefail
D="$HOME/build-scratch/arcadedb-13096"; V="$D/v3"; S=/tmp/v3s
rm -f "$V/logs/DRIFT_DONE"; mkdir -p "$V/drift-out" "$V/work"
run() { # jdk image eng jars
  local jdk=$1 image=$2 eng=$3 jars=$4 w="$V/work/drift-jdk$1-$3"
  case "$w" in "$V"/work/*) rm -rf "$w" ;; *) return 2 ;; esac
  mkdir -p "$w" && cp -a "$V/golden/binary-rerank-cost" "$w/" || return 2
  docker run --rm --name "v3-drift-$jdk-$eng" --cpuset-cpus=12-13 --memory=10g -u "$(id -u):$(id -g)" -e HOME=/hm \
    -v "$jars:/jars:ro" -v "$S:/v:ro" -v "$w:/work" -v "$D/home:/hm:ro" -w /work \
    --entrypoint bash "$image" -c "nice -n 19 java -Xmx5g --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED --class-path '/jars/*' /v/Drift11298.java dir=/work label=jdk$jdk-$eng 2>&1 | grep DRIFT" \
    > "$V/drift-out/jdk$jdk-$eng.txt" 2>&1
  echo "drift jdk$jdk $eng rc=$?"
  rm -rf "$w"
}
run 25 eclipse-temurin:25-jdk before "$V/jars/11298-before-jdk25"
run 25 eclipse-temurin:25-jdk cur "$D/jars/jdk25"
run 21 maven:3.9-eclipse-temurin-21 before "$V/jars/11298-before-jdk21"
run 21 maven:3.9-eclipse-temurin-21 cur "$D/jars/jdk21"
touch "$V/logs/DRIFT_DONE"
