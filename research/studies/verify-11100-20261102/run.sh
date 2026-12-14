#!/usr/bin/env bash
# run.sh ROLE   (ROLE = parent | head; the commits are in shas.sh): Verify11100 on JDK 21 and on JDK 25 against the engine jars of that commit
# (~/build-scratch/jars-<sha10>/arcadedb-lib, made by jars.sh). Docker eclipse-temurin:JDK-jdk, cores $CPUS (default 8-11), -m 2g, -Xmx1g, javac and java in the same container
# (the pattern of verify-10863-20261101/run.sh). MEASURE 0: correctness only, no timings are reported as results.
# Env: N0 (preload, default 20000), CHURN_SEC (default 20), REPS_MANUAL (default 5), REPS_ASYNC (default 3), VERIFY_DEADLINE_SEC (Java watchdog, default 1500 per JDK run).
# Output: ~/build-scratch/verify-11100-20261102/ROLE-SHA10-jdkN.log (raw) and .txt (NOTE/CHECK/RESULT lines), ROLE-SHA10.buildinfo (BUILD-INFO.txt of the jars).
# Exit 1 when the jars are not this commit, or a run has no RESULT line (compile error, crash, watchdog).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/shas.sh"
role=${1:?usage: run.sh parent|head}
case "$role" in parent) full=$PARENT;; head) full=$HEAD;; *) echo "unknown role $role" >&2; exit 2;; esac
s=${full:0:10}; J=$HOME/build-scratch/jars-$s; O=$HOME/build-scratch/verify-11100-20261102; CPUS=${CPUS:-8-11}
N0=${N0:-20000}; CHURN_SEC=${CHURN_SEC:-20}; REPS_MANUAL=${REPS_MANUAL:-5}; REPS_ASYNC=${REPS_ASYNC:-3}; DEADLINE=${VERIFY_DEADLINE_SEC:-1500}
mkdir -p "$O"
grep -q "$full" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $full: run jars.sh first" >&2; exit 1; }
[ -d "$J/arcadedb-lib" ] || { echo "$J/arcadedb-lib missing" >&2; exit 1; }
cp "$J/BUILD-INFO.txt" "$O/$role-$s.buildinfo"
rc=0
for jdk in 21 25; do
  T=$role-$s-jdk$jdk
  cname=v11100-$role-jdk$jdk
  timeout 2400 docker run --rm --name "$cname" --cpuset-cpus "$CPUS" -m 2g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -w /tmp -e VERIFY_DEADLINE_SEC="$DEADLINE" "eclipse-temurin:${jdk}-jdk" bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify11100.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' Verify11100 /tmp/db $role $N0 $CHURN_SEC $REPS_MANUAL $REPS_ASYNC" > "$O/$T.log" 2>&1
  [ $? -eq 124 ] && docker rm -f -v "$cname" > /dev/null 2>&1
  grep -aoE "(NOTE|CHECK|RESULT) .*" "$O/$T.log" > "$O/$T.txt"   # 2026-11-01: engine log lines end without a newline, so a marker can follow one on the same line
  grep -aq "RESULT fails=" "$O/$T.log" || { echo "empty run $T"; tail -n 20 "$O/$T.log"; rc=1; }
done
exit $rc
