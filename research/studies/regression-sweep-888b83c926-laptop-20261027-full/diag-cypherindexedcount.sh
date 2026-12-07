#!/usr/bin/env bash
# diag-cypherindexedcount.sh (2026-10-28): the timed sweep stopped at cypherindexedcount jdk25 (round 0 failed 3 times within a second each; the round output is
# deleted on failure). Compile and run CypherIndexedCount once against both libraries on JDK 25, small N, KEEPING the output: out-diag/<lib>.log. MEASURE 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); P=$H/../regression-sweep-66e6cadca0-20261021/src; O=$H/out-diag; mkdir -p "$O"
for s in e5040d0339 888b83c926; do
  J=$HOME/build-scratch/jars-$s/arcadedb-lib
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$P:/w:ro" -w /tmp eclipse-temurin:25-jdk bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/CypherIndexedCount.java && java -Xmx2g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' CypherIndexedCount /tmp/db 20000 2000 2; echo \"# exit \$?\"" > "$O/$s.log" 2>&1
  echo "== $s: $(grep -c . "$O/$s.log") lines, last: $(tail -n 1 "$O/$s.log")"
done
