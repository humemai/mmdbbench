#!/usr/bin/env bash
# run-10741.sh JARS_DIR OUTDIR: the issue's scenario in docker (JDK 21 and 25, cores 4,5): Writer10741 makes the batch and is killed with SIGKILL after "edges flushed",
# the database is copied, Verify10741 runs plain FIX on the killed database and FIX DELETE ORPHANS on the copy. Logs: OUTDIR/jdkNN-10741.log. Untimed.
set -u
J=$1; O=$2; H=$(cd "$(dirname "$0")" && pwd); rc=0; mkdir -p "$O"
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -v "$O:/o" -w /w eclipse-temurin:$v-jdk bash -c '
    set -u; mkdir -p /tmp/c && javac -cp "/jars/*" -d /tmp/c Writer10741.java Verify10741.java || exit 2
    rm -rf /tmp/gbdb /tmp/gbdb2
    java -Xmx1g -cp "/jars/*:/tmp/c" Writer10741 /tmp/gbdb > /tmp/writer.log 2>&1 &
    pid=$!
    for i in $(seq 1 600); do grep -q "edges flushed" /tmp/writer.log && break; sleep 0.5; done
    grep -q "edges flushed" /tmp/writer.log || { echo "CHECK FAIL writer never printed edges flushed"; cat /tmp/writer.log; exit 3; }
    kill -9 $pid; wait $pid 2>/dev/null
    echo "writer killed with SIGKILL"; cp -r /tmp/gbdb /tmp/gbdb2
    rc=0
    java -Xmx1g -cp "/jars/*:/tmp/c" Verify10741 fix /tmp/gbdb || rc=1
    java -Xmx1g -cp "/jars/*:/tmp/c" Verify10741 delete /tmp/gbdb2 || rc=1
    exit $rc' > "$O/jdk$v-10741.log" 2>&1 || rc=1
  grep -E '^(CHECK|RESULT)' "$O/jdk$v-10741.log"
done
exit $rc
