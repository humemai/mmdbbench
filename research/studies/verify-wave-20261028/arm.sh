#!/usr/bin/env bash
# arm.sh ISSUE JARS_DIR TAG [control]: one verification program (ISSUE = 10684 | 10655 | 10661 | 10658) against one engine library, on JDK 21 and JDK 25 (docker eclipse-temurin, cores 4,5, -m 3g, -Xmx2g, Serial GC, compact headers on 25).
# Output: out/ISSUE-TAG.txt (header, then the CHECK/RESULT/INFO lines of each JDK) and out/ISSUE-TAG-jdkNN.log (raw). Exit 1 on any FAIL, except with `control` (a pre-fix library is expected to FAIL; the exit is 0 and rc is printed).
# Run from the MEASURE lane (MEASURE 1: alone). Untimed: the figures are bytes, counts and page reads; wall times, where printed, are information only.
set -u
I=$1; J=$2; T=$3; C=${4:-}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; rc=0
case $I in
  10684) PROG=Verify10684; ARGS="/tmp/db" ;;
  10655) PROG=Alloc10655; ARGS="/tmp/db 1000000 10 7" ;;
  10661) PROG=Alloc10661; ARGS="/tmp/db 100000 100000 7" ;;
  10658) PROG=Probe10658; ARGS="/tmp/db 200000 5 100" ;;
  *) echo "unknown issue $I" >&2; exit 2 ;;
esac
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
{ echo "=== #$I tag $T $(date -u +%FT%TZ)"
  echo "engine library $J: $(grep -m1 '^commit' "$J/../BUILD-INFO.txt" 2>/dev/null)"
  sha256sum "$J"/arcadedb-engine-*.jar
  for v in 21 25; do
    X=""; [ "$v" = 25 ] && X="-XX:+UseCompactObjectHeaders"
    echo "--- JDK $v"
    docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:$v-jdk bash -c \
      "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/$PROG.java && java -Xmx2g -XX:+UseSerialGC $X $JOPTS -cp '/jars/*:/tmp/c' $PROG $ARGS" > "$O/$I-$T-jdk$v.log" 2>&1 || { rc=1; echo "jdk$v rc=1"; }
    grep -aE '^(INFO|CHECK|RESULT)' "$O/$I-$T-jdk$v.log"
    grep -aqE '^RESULT fails=' "$O/$I-$T-jdk$v.log" || { rc=1; echo "jdk$v: no RESULT fails line (empty run)"; tail -n 15 "$O/$I-$T-jdk$v.log"; }
  done
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$O/$I-$T.txt" 2>&1
[ "$C" = control ] && exit 0
[ "$rc" -eq 0 ]
