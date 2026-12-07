#!/usr/bin/env bash
# run.sh <label> <jdk 25|21> <OlapQ1 args...>: OlapQ1 against ~/build-scratch/perf-9496/lib-<label> (CI main lib with the engine
# jar built by build.sh) in eclipse-temurin:<jdk>-jdk on $CPUS (default 12-15), -m 6g, -Xms4g -Xmx4g, txWalFlush=0. JOPTS adds JVM flags.
set -e
ARM=$1; JDK=$2; shift 2
CPUS=${CPUS:-12-15}
B=$HOME/build-scratch/perf-9496; LIB=$B/lib-$ARM; W=$B/w
R=$(cd "$(dirname "$0")" && pwd)
CLS=$B/cls-$JDK; mkdir -p "$CLS"
D="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 6g -e HOME=/w -v $LIB:/alib:ro -v $R:/src:ro -v $W:/w -v $CLS:/cls -w /w eclipse-temurin:$JDK-jdk"
[ -f "$CLS/OlapQ1.class" ] || $D javac -nowarn -cp '/alib/*' -d /cls /src/OlapQ1.java
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$D java -Xms4g -Xmx4g $EXTRA -Darcadedb.txWalFlush=0 ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
  -cp "/alib/*:/cls" OlapQ1 "$@" 2>&1 | sed -E 's/.*(RESULT |LOOP_START)/\1/' | grep -E '^(ENGINE|RESULT|LOOP|====|Exception|Caused|[ +|]|\s+at )' | grep -v -E 'Truffle|polyglot|log.file' || true
