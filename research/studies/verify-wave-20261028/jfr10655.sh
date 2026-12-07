#!/usr/bin/env bash
# jfr10655.sh JARS_DIR TAG [ROWS] [REPS]: Alloc10655 on JDK 25 (docker eclipse-temurin:25-jdk, cores 4,5, -m 3g, -Xmx2g, Serial GC, compact headers) under a JFR
# recording (settings=profile), then `jfr print --json --events jdk.ObjectAllocationSample --stack-depth 64` into out/jfr-TAG.json. Where the JDK 25 +48 B per scanned row
# of ae5482570c (vs fe0a2f4aa0, the bisect of 2026-10-28) is allocated: jfr_diff.py compares two of these files. Untimed. Run from the MEASURE lane (MEASURE 1).
set -u
J=$1; T=$2; ROWS=${3:-1000000}; REPS=${4:-7}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -v "$O:/o" -w /tmp eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Alloc10655.java && java -Xmx2g -XX:+UseSerialGC -XX:+UseCompactObjectHeaders -XX:StartFlightRecording=filename=/tmp/r.jfr,settings=profile $JOPTS -cp '/jars/*:/tmp/c' Alloc10655 /tmp/db $ROWS 10 $REPS && jfr print --json --events jdk.ObjectAllocationSample --stack-depth 64 /tmp/r.jfr > /o/jfr-$T.json" > "$O/jfr-$T.log" 2>&1; rc=$?
grep -aE '^RESULT (B_per|fails)' "$O/jfr-$T.log"
[ -s "$O/jfr-$T.json" ] || { echo "no JFR output (rc=$rc)"; tail -n 15 "$O/jfr-$T.log"; exit 1; }
exit $rc
