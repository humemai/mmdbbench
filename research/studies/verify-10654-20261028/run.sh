#!/usr/bin/env bash
# run.sh JARS_DIR TAG: the #10654 allocation program (Alloc10654.java) against one engine library, on JDK 21 and JDK 25 (docker eclipse-temurin, cores 4,5, -m 6g, -Xmx4g, Serial GC, compact headers on 25).
# ROWS=2000000 as in the issue and the PR (one run is about a minute; the heap and the row count are the issue's, kept for both libraries). A bytes measurement: both outcomes are findings.
# Output: out/TAG.txt (header, then the INFO/CHECK/RESULT lines of each JDK) and out/TAG-jdkNN.log (raw). Exit 0 when each JDK printed its "RESULT fails=" line (also fails>0), 1 on an empty run.
# Run from the MEASURE lane (MEASURE 1: alone). Untimed.
set -u
J=$1; T=$2; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; rc=0; ROWS=${ROWS:-2000000}; PROG=Alloc10654
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
{ echo "=== #10654 tag $T rows=$ROWS $(date -u +%FT%TZ)"
  echo "engine library $J: $(grep -m1 '^commit' "$J/../BUILD-INFO.txt" 2>/dev/null) $(head -n 1 "$J/../BUILD-INFO.txt" 2>/dev/null)"
  sha256sum "$J"/arcadedb-engine-*.jar
  for v in 21 25; do
    X=""; [ "$v" = 25 ] && X="-XX:+UseCompactObjectHeaders"
    echo "--- JDK $v"
    docker run --rm --cpuset-cpus 4,5 -m 6g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:$v-jdk bash -c \
      "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/$PROG.java && java -Xmx4g -XX:+UseSerialGC $X $JOPTS -cp '/jars/*:/tmp/c' $PROG $ROWS /tmp/db" > "$O/$T-jdk$v.log" 2>&1
    echo "jdk$v java exit=$?"
    grep -aE '^(INFO|CHECK|RESULT)' "$O/$T-jdk$v.log"
    grep -aqE '^RESULT fails=' "$O/$T-jdk$v.log" || { rc=1; echo "jdk$v: no RESULT fails line (empty run)"; tail -n 15 "$O/$T-jdk$v.log"; }
  done
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$O/$T.txt" 2>&1
[ "$rc" -eq 0 ]
