#!/usr/bin/env bash
# run.sh: ExplicitBuildStallsSearch on JDK 21 and 25 against CI-built engine jars of SHA (default: upstream main 195354fd74). Output ~/build-scratch/vebbs-issue/<sha10>-jdkN.log
set -u
H=$(cd "$(dirname "$0")" && pwd); SHA=${SHA:-195354fd74528a9bf874cda6d79bb015ab703a60}; J=$HOME/build-scratch/jars-${SHA:0:10}; O=$HOME/build-scratch/vebbs-issue; CPUS=${CPUS:-14,15}
case $CPUS in 6,7|6|7) echo "never on the timed cores 6,7" >&2; exit 4;; esac
grep -q "$SHA" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $SHA" >&2; exit 1; }
mkdir -p "$O" || exit 1; rc=0
for jdk in ${JDKS:-21 25}; do
  L=$O/${SHA:0:10}-jdk$jdk.log
  timeout 900 docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 4g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${jdk}-jdk" \
    bash -c "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/ExplicitBuildStallsSearch.java && java -cp '/jars/*:/tmp/c' ExplicitBuildStallsSearch /tmp/db" > "$L" 2>&1
  grep -aoE "(search before the rebuild|engine [0-9]).*" "$L" || { echo "no result line in $L"; tail -n 20 "$L"; rc=1; }
done
exit $rc
