#!/usr/bin/env bash
# run.sh ROLE   (ROLE = parent | merge | main; the commits are in shas.sh): Verify10863 on JDK 21 and on JDK 25 against the engine jars of that commit
# (~/build-scratch/jars-<sha10>/arcadedb-lib, made by jars.sh). Docker eclipse-temurin:JDK-jdk, cores $CPUS (default 8-11), -m 2g, -Xmx1g, javac and java in the same container
# (the pattern of repros/verify-10894-20261029/run.sh). MEASURE 0: correctness only, no timings.
# Output: ~/build-scratch/verify-10863-20261101/ROLE-SHA10-jdkN.log (raw) and .txt (NOTE/CHECK/RESULT lines), ROLE-SHA10.buildinfo (BUILD-INFO.txt of the jars).
# Exit 1 when the jars are not this commit, or a run has no RESULT line (compile error, crash).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/shas.sh"
role=${1:?usage: run.sh parent|merge|main}
case "$role" in parent) full=$PARENT;; merge) full=$MERGE;; main) full=$MAIN;; *) echo "unknown role $role" >&2; exit 2;; esac
s=${full:0:10}; J=$HOME/build-scratch/jars-$s; O=$HOME/build-scratch/verify-10863-20261101; CPUS=${CPUS:-8-11}
mkdir -p "$O"
grep -q "$full" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $full: run jars.sh first" >&2; exit 1; }
[ -d "$J/arcadedb-lib" ] || { echo "$J/arcadedb-lib missing" >&2; exit 1; }
cp "$J/BUILD-INFO.txt" "$O/$role-$s.buildinfo"
rc=0
for jdk in 21 25; do
  T=$role-$s-jdk$jdk
  docker run --rm --cpuset-cpus "$CPUS" -m 2g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${jdk}-jdk" bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify10863.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' Verify10863 /tmp/db $role" > "$O/$T.log" 2>&1
  grep -aoE "(NOTE|CHECK|RESULT) .*" "$O/$T.log" > "$O/$T.txt"   # 2026-11-01: engine log lines end without a newline, so a marker can follow one on the same line
  grep -aq "RESULT fails=" "$O/$T.log" || { echo "empty run $T"; tail -n 20 "$O/$T.log"; rc=1; }
done
exit $rc
