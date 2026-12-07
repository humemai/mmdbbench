#!/usr/bin/env bash
# inner.sh: build 3 trees once, then alternate PageSnapshotTest runs (free CPUs and one CPU)
set -u; D=$HOME/build-scratch/ps
cutoff() { h=$(date +%H%M); [ "$h" -ge 0130 ] && [ "$h" -lt 0700 ]; }
if cutoff; then echo "LATE start $(date)" > $D/late; exit 3; fi
dk() { s=$1; cs=$2; log=$3; shift 3; W=$HOME/build-scratch/ps-$s; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
  docker run --rm -m 5g ${cs:+--cpuset-cpus=$cs} --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
    maven:3.9-eclipse-temurin-21 mvn -B "$@" > $log 2>&1; }
SF="-pl engine -am -Dtest=PageSnapshotTest -Dsurefire.failIfNoSpecifiedTests=false -DargLine= -Djacoco.skip=true"
run() { phase=$1; cs=$2; s=$3; i=$4; cutoff && { echo "LATE $phase $s $i $(date)" >> $D/results.txt; return; }
  L=$D/run-$phase-$s-$i.log; dk $s "$cs" $L surefire:test $SF
  echo "$phase $s $i | $(grep -m1 'Tests run:.*PageSnapshotTest' $L | sed 's/.*Tests run/Tests run/' | cut -c1-80) | $(grep -c 'barrierProducesAConsistentPointInTimeUnderConcurrentWriters.*\(FAIL\|ERROR\)' $L) barrierfail" >> $D/results.txt; }
rm -f $D/.done2
for i in $(seq 21 80); do for s in ee04 parent; do run one 5 $s $i; done; done
date > $D/.done2
