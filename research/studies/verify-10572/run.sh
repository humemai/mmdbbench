#!/usr/bin/env bash
# REMOVE WHEN: the verification comment for ArcadeData/arcadedb#10572 is posted or dropped.
# usage: run.sh SHA10 JDK PROGRAM(without .java) MODE_ARGS...  -> logs/PROGRAM-SHA10-JDK.txt. Docker cores 8-11, nice 10, small heap, container name v10572-*.
# The program gets /d/db as its first argument (a scratch directory per run, removed afterwards) unless NODB=1.
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; S=$3; shift 3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p "$HERE/logs" ~/build-scratch/v10572; D=$(mktemp -d ~/build-scratch/v10572/run-XXXX); O="$HERE/logs/$S-$B-$J.txt"
if [ $# -ge 1 ] && [ "${1}" = cases ]; then ARGS="cases /d/db"; elif [ "$S" = Tx10346 ]; then ARGS="/d/db"; else ARGS=""; fi
[ "$S" = RoStale ] && ARGS="/d/db"
docker run --rm --name v10572-$B-$J-$S-$$ --cpuset-cpus 8-11 -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx512m $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$S.java $ARGS > "$O" 2>&1
rm -rf "$D"; grep -a -c . "$O"
