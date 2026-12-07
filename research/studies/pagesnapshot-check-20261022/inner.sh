#!/usr/bin/env bash
# inner.sh: build 3 trees once, then alternate PageSnapshotTest runs (free CPUs and one CPU)
set -u; D=$HOME/build-scratch/ps
cutoff() { h=$(date +%H%M); [ "$h" -ge 0130 ] && [ "$h" -lt 0700 ]; }
if cutoff; then echo "LATE start $(date)" > $D/late; exit 3; fi
dk() { s=$1; cs=$2; log=$3; shift 3; W=$HOME/build-scratch/ps-$s; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
  docker run --rm -m 5g ${cs:+--cpuset-cpus=$cs} --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
    maven:3.9-eclipse-temurin-21 mvn -B "$@" > $log 2>&1; }
for s in ee04 parent pr; do echo "build $s $(date +%T)"; dk $s "" $D/build-$s.log -q -DskipTests -Dmaven.javadoc.skip=true -pl engine -am test-compile || { echo "BUILD FAILED $s"; exit 1; }; done
SF="-pl engine -am -Dtest=PageSnapshotTest -Dsurefire.failIfNoSpecifiedTests=false -DargLine= -Djacoco.skip=true"
run() { phase=$1; cs=$2; s=$3; i=$4; cutoff && { echo "LATE $phase $s $i $(date)" >> $D/results.txt; return; }
  L=$D/run-$phase-$s-$i.log; dk $s "$cs" $L surefire:test $SF
  echo "$phase $s $i | $(grep -m1 'Tests run:.*PageSnapshotTest' $L | sed 's/.*Tests run/Tests run/' | cut -c1-80) | $(grep -c 'barrierProducesAConsistentPointInTimeUnderConcurrentWriters.*\(FAIL\|ERROR\)' $L) barrierfail" >> $D/results.txt; }
for phase in free one; do cs=""; [ $phase = one ] && cs=5
  for i in $(seq 1 10); do for s in ee04 parent; do run $phase "$cs" $s $i; done; [ $i -le 5 ] && run $phase "$cs" pr $i; done
done
date > $D/.done
