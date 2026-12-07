#!/usr/bin/env bash
# JVM (JDK 21, Serial GC) survivor measurement of the docs + graph phases, UNTIMED. Run inside quiet_build.sh:
#   NEED_GB=10 JOB_MEM_GB=11 quiet_build.sh ./run_jvm.sh JARS_SHA TAG XMN HIST [JFR]
# JARS_SHA: dir ~/build-scratch/jars-JARS_SHA/arcadedb-lib; TAG: output dir name; XMN: young size (e.g. 2730m); HIST=1 adds live histograms (forces full GCs) and JFR=1 OldObjectSample dumps.
set -u; A=$(cd "$(dirname "$0")" && pwd); SHA=$1; TAG=$2; XMN=$3; HIST=${4:-0}; JFR=${5:-0}
L=$HOME/build-scratch/jars-$SHA/arcadedb-lib; OUT=$A/out-$TAG; W=$HOME/build-scratch/gc-survivors/work-$TAG; mkdir -p $OUT $W; rm -f $OUT/done
IMG=maven:3.9-eclipse-temurin-21; CP="$L/*"
SIZES=${SIZES:-"2000000 600000 1800000 0 0 128 0"}
JFROPT=""; [ "$JFR" = 1 ] && JFROPT="-XX:FlightRecorderOptions:old-object-queue-size=10000 -XX:StartFlightRecording=settings=none,jdk.OldObjectSample#enabled=true,jdk.OldObjectSample#cutoff=infinity,jdk.OldObjectSample#stackTrace=true"
mkdir -p $OUT/cls
docker run --rm --user $(id -u):$(id -g) -v $A:$A -v $L:$L:ro -w $A $IMG bash -c "javac -cp '$CP' -d $OUT/cls SurvivorPhases.java" > $OUT/javac.log 2>&1 || { cat $OUT/javac.log; exit 1; }
docker run --rm -m 10g --cpuset-cpus 4,5,8-15 --user $(id -u):$(id -g) -v $A:$A -v $L:$L:ro -v $W:$W -v $OUT:$OUT -w $W $IMG bash -c "java -XX:+UseSerialGC -Xmx8g -Xms8g -Xmn$XMN ${EXTRA:-} -Dsv.hist=$([ $HIST = 1 ] && echo true || echo false) -Dsv.jfr=$([ $JFR = 1 ] && echo true || echo false) -Dsv.out=$OUT $JFROPT '-Xlog:gc,gc+age=trace,gc+heap=debug:file=$OUT/gc.log:uptime,tags' -cp '$OUT/cls:$CP' SurvivorPhases $SIZES $OUT/phases.tsv" > $OUT/run.log 2>&1
echo "rc=$?" >> $OUT/run.log
rm -rf $W
date -Is > $OUT/done
