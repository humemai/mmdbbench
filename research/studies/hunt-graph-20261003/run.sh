#!/usr/bin/env bash
# run.sh CLASS LIB(new|oct) JDK(25|21) [args...]: compile and run one probe against extracted jars; db dir under ./disk
CLASS=$1; L=$2; JDK=$3; shift 3
D=~/build-scratch/hunt-graph; T=$(mktemp -d $D/run-XXXXXX); mkdir -p $T/cls $T/disk; cp $D/src/*.java $T/
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-15 -m 10g -e HOME=/w -v $T:/w -v $D/lib-$L:/alib:ro -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/alib/*' -d /w/cls $CLASS.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx8g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' $CLASS /w/disk/db "$@" 2>&1 \
  | grep -E "RESULT|Exception|Error|MISMATCH|DIFF|deleted c|with view|no view" | head -3000
rm -rf $T
