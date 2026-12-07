#!/usr/bin/env bash
# run-10712.sh JARS_DIR OUTDIR: Verify10712 in docker (JDK 21 and 25, cores 4,5, 4 GB): REPEATABLE_READ counts repeat, READ_COMMITTED counts follow commits, LOCK TYPE keeps a scan
# from seeing part of a commit; the partial-scan rate without the lock is reported (INFO lines, by design). Logs: OUTDIR/jdkNN-10712.log. Untimed.
set -u
J=$1; O=$2; H=$(cd "$(dirname "$0")" && pwd); rc=0; mkdir -p "$O"
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 4g -v "$J:/jars:ro" -v "$H:/w:ro" -w /w eclipse-temurin:$v-jdk bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c Verify10712.java && java -Xmx2g -cp '/jars/*:/tmp/c' Verify10712 /tmp/db10712" > "$O/jdk$v-10712.log" 2>&1 || rc=1
  grep -E 'CHECK (ok|FAIL)|^RESULT|^INFO' "$O/jdk$v-10712.log"
done
exit $rc
