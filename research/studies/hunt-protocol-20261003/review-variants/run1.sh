#!/usr/bin/env bash
# run1.sh JAVA_FILE JDK [LIB=cecb]: compile and run one file (in-process server or embedded) against hunt-proto/lib-LIB + client drivers
F=$(readlink -f "$1"); J=$2; L=${3:-cecb}; N=$(basename "$F" .java)
CD=~/build-scratch/hunt-proto/clientdeps/lib; LD=~/build-scratch/hunt-proto/lib-$L
T=$(mktemp -d ~/build-scratch/hunt-proto/review-XXXXXX); mkdir -p $T/cls $T/disk; cp "$F" $T/
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-15 -m 10g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"
$RUN eclipse-temurin:$J-jdk javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls $N.java 2>&1 | grep -v '^Note'
X=""; [ "$J" = 25 ] && X=-XX:+UseCompactObjectHeaders
$RUN eclipse-temurin:$J-jdk java -Xmx4g $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/clib/*:/w/cls' $N /w/disk 2> $T/err.log
grep -E "Exception|Error" $T/err.log | grep -vE "^WARNING" | head -5 | sed 's/^/  [stderr] /'
rm -rf $T
