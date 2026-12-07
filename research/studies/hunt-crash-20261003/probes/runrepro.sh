#!/usr/bin/env bash
# runrepro.sh JAVAFILE LIB JDK ARGS... : compile and run a single-file repro; the db is /w/db on a fresh real-disk dir, ARGS follow the db path
F=$(readlink -f "$1"); LIB=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $LIB in cecb|oct|2691|b22b) LD=~/build-scratch/hunt-schema/lib-$LIB;; *) LD=$LIB;; esac
T=$(mktemp -d ~/build-scratch/hunt-crash/repro-XXXXXX); mkdir -p $T/cls; cp "$F" $T/
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-11 -m 8g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -w /w"
IMG=eclipse-temurin:$JDK-jdk
$RUN $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note'
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN $IMG java -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/db "$@" > $T/run.out 2>&1
grep -v -E "^(WARNING|\[|\*|Execution|The following|For more|To disable)| INFO | WARNI " $T/run.out | head -${LINES_MAX:-40}
[ -n "$KEEP" ] && cp $T/run.out $KEEP; rm -rf $T
