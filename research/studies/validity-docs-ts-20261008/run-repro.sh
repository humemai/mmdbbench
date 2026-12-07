#!/usr/bin/env bash
# usage: run-repro.sh <Class> <build: main|off> <jdk: 21|25> [args...]   (one container, cores 10-11, 4 GB, Xmx2g)

H=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/validity-docs-ts-20261008; W=$BUILD_SCRATCH/validity-20261008
C=$1; B=$2; J=$3; shift 3
case $B in main) LIB=lib-main;; off) LIB=lib-official;; *) LIB=lib-$B;; esac
mkdir -p $W/r/cls-$C-$B; rm -rf $W/r/db-$C-$B-$J
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v $W:/l -v $H:/h:ro eclipse-temurin:21-jdk javac -nowarn -cp "/l/$LIB/*" -d /l/r/cls-$C-$B /h/src/$C.java 2>&1 | sed "s/.*TimeSeries SIMD vector ops enabled//" | grep "^RESULT\|^ArcadeDB\|Exception\|query:"
OPT="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xms2g -Xmx2g"; [ $J = 25 ] && OPT="$OPT -XX:+UseCompactObjectHeaders"
docker run --rm --cpuset-cpus 10-11 -m 4g --memory-swap 4g --user $(id -u):$(id -g) -e HOME=/tmp -w /l/r -v $W:/l eclipse-temurin:$J-jdk java $OPT -cp "/l/r/cls-$C-$B:/l/$LIB/*" $C /l/r/db-$C-$B-$J "$@" 2>&1 | grep -v "^WARNING\|^Cannot create log\|Can.t load log\|^java.nio.file\|^\sat \|SIMD\|polyglot\|Truffle\|^\* \|^Execution\|^The following\|^For more\|^To disable\|engine\]"
rm -rf $W/r/db-$C-$B-$J
