#!/usr/bin/env bash
# usage: run_job.sh : jars of main (9b7cd9a5eb) and the branch, then Alloc10656 on both, JDK 25 and 21, 2M rows, 30 runs, 2 repeats each, same JVM flags on both sides. Untimed. Output: logs/alloc-*.txt, logs/alloc.done
set -u
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10656-varint-20261026; L=$N/logs; W=$BUILD_SCRATCH/wt-10656-varint; V=$HOME/build-scratch/p10656-run
mkdir -p $V; BASE=9b7cd9a5eb; HEAD=$(git -C $W rev-parse --short=10 perf/10656-varint-no-alloc)
[ -f $HOME/build-scratch/jars-p10656-base/BUILD-INFO.txt ] || bash $N/jar_job.sh base $BASE; [ -f $HOME/build-scratch/jars-p10656-head/BUILD-INFO.txt ] || bash $N/jar_job.sh head $HEAD
[ -f $HOME/build-scratch/jars-p10656-base/BUILD-INFO.txt ] && [ -f $HOME/build-scratch/jars-p10656-head/BUILD-INFO.txt ] || { echo "jar build failed" > $L/alloc.done; exit 1; }
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
jr() { local J=$1 ENG=$2 D=$3; shift 3; local X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
  docker run --rm --name p10656-run-$$-$RANDOM --cpuset-cpus 8-11 -m 6g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$HOME/build-scratch/jars-p10656-$ENG/arcadedb-lib:/alib:ro" -v "$N/src:/src:ro" \
    eclipse-temurin:$J-jdk nice -n 10 java -Xmx4g -XX:+UseSerialGC $X $JOPTS -cp '/alib/*' /src/Alloc10656.java "$@"; }
rm -rf $V/db; mkdir -p $V/db0; jr 21 base $V/db0 load /d/db 2000000 > $L/alloc-load.txt 2>&1
for J in 25 21; do for r in 1 2; do for eng in base head; do
  D=$V/run; rm -rf $D; mkdir -p $D; cp -r $V/db0/db $D/db
  jr $J $eng $D scan /d/db 30 > $L/alloc-$eng-jdk$J-r$r.txt 2>&1
  grep -aq 'RESULT phase=iterate_type' $L/alloc-$eng-jdk$J-r$r.txt || { echo "EMPTY RUN $eng $J $r" > $L/alloc.done; exit 1; }
  echo "[$eng JDK $J run $r] $(grep -a RESULT $L/alloc-$eng-jdk$J-r$r.txt | sed 's/^.*RESULT //' | tr '\n' ' ')" >> $L/alloc-summary.txt
done; done; done
rm -rf $V; echo "done" > $L/alloc.done
