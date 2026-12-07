#!/bin/bash
# usage: run.sh <label: main|r2> <jdk: 25|21> <mode: load|run> [phase] [queries] [extra java -D opts...]
# Memory gate: MemAvailable - 8 GB must stay >= 8 GB (wait, never shrink).
HERE="$(cd "$(dirname "$0")" && pwd)"
LABEL=$1; JDK=$2; MODE=$3; PHASE=$4; QS=$5; shift 5 2>/dev/null
case $LABEL in main) LIB=~/build-scratch/jars-5fbf2c0ff8/arcadedb-lib;; r2) LIB=~/build-scratch/jars-e5040d0339/arcadedb-lib;; esac
D=$HOME/build-scratch/golap-$LABEL            # database dir kept across queries
DATA=$HOME/build-scratch/golap-data/sf1full
mkdir -p $D
FLAGS="-Xmx5g --add-modules=jdk.incubator.vector"; [ $JDK = 25 ] && FLAGS="$FLAGS -XX:+UseCompactObjectHeaders"
IMG=eclipse-temurin:$JDK-jdk; [ $JDK = 21 ] && IMG=eclipse-temurin:21-jdk
gate() { while :; do a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((a-8)) -ge 8 ] && break; sleep 30; done; }
docker_run() {
  gate
  docker run --rm --cpuset-cpus 4-7 -m 8g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$DATA:/data:ro" -v "$LIB:/alib:ro" -v "$HERE:/src:ro" $IMG \
    java $FLAGS $JOPTS -cp '/alib/*' /src/Golap.java "$@"
}
if [ $MODE = load ]; then docker_run load /d/db /data; exit; fi
OPTS="$*"
REM=$QS
while [ -n "$REM" ]; do
  JOPTS="$OPTS" docker_run run /d/db $PHASE $REM 120 | tee -a $HERE/out/$LABEL-j$JDK-$PHASE.txt
  rc=${PIPESTATUS[0]}
  [ $rc = 3 ] || break
  last=$(grep TIMEOUT $HERE/out/$LABEL-j$JDK-$PHASE.txt | tail -1 | awk '{print $3}')
  REM=$(echo $REM | tr ',' '\n' | awk -v l=$last 'f{printf "%s%s",(n++?",":""),$0} $0==l{f=1}')
done
