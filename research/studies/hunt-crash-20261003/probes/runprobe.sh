#!/usr/bin/env bash
# runprobe.sh JAVAFILE DBDIR [lib=cecb] [jdk=25] : compile and run one probe class against a database directory (mounted rw at /w/db)
F=$(readlink -f "$1"); D=$(readlink -f "$2"); LIB=${3:-cecb}; JDK=${4:-25}; C=$(basename "$F" .java)
case $LIB in cecb|oct|2691|b22b) LD=~/build-scratch/hunt-schema/lib-$LIB;; *) LD=$LIB;; esac
T=$(mktemp -d ~/build-scratch/hunt-crash/probe-XXXXXX); mkdir -p $T/cls; cp "$F" $T/
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-11 -m 8g -e HOME=/w -e TZ=UTC -v $T:/w -v $D:/w/db -v $LD:/alib:ro -w /w"
IMG=eclipse-temurin:$JDK-jdk
$RUN --name huntcrash-probe-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note'
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name huntcrash-probe $IMG java -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/db "${@:5}" 2>&1 | grep -v "^WARNING\|^\[\|Execution without\|The following cause\|For more information\|To disable\|^\*"
rm -rf $T
