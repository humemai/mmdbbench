#!/usr/bin/env bash
# build harness, run the four scale-probe phases on the JVM (JDK 21, Serial GC) under JFR ObjectAllocationSample, analyze. UNTIMED.
# usage (inside quiet_build.sh): SIZES="ndoc nv ne nreads nvec dim nq" run.sh JARS_SHA
set -u; A=$(cd "$(dirname "$0")" && pwd); cd "$A"; SHA=${1:-d8ea9ec589}; L=$HOME/build-scratch/jars-$SHA/arcadedb-lib; OUT=${OUT:-$A/out-$SHA}; mkdir -p $OUT; rm -f $OUT/done
SIZES=${SIZES:-"2000000 600000 1800000 300000 200000 128 3000"}
IMG=maven:3.9-eclipse-temurin-21; CP="$L/*"
docker run --rm --user $(id -u):$(id -g) -v $A:$A -v $L:$L:ro -w $A $IMG bash -c "mkdir -p $OUT/cls && javac -cp '$CP' -d $OUT/cls AllocPhases.java Analyze.java" > $OUT/javac.log 2>&1 || { cat $OUT/javac.log; exit 1; }
docker run --rm -m 7g --cpuset-cpus 4,5,8-15 --user $(id -u):$(id -g) -v $A:$A -v $L:$L:ro -w $OUT $IMG bash -c "java -XX:+UseSerialGC -Xmx4g -Xmn256m '-XX:StartFlightRecording=filename=$OUT/alloc.jfr,settings=profile,jdk.ObjectAllocationSample#throttle=5000/s' -cp '$OUT/cls:$CP' AllocPhases $SIZES $OUT/phases.tsv" > $OUT/run.log 2>&1
docker run --rm --user $(id -u):$(id -g) -v $A:$A -w $OUT $IMG java -cp $OUT/cls Analyze $OUT/alloc.jfr $OUT/phases.tsv 25 > $OUT/analysis.txt 2>&1
date -Is > $OUT/done
