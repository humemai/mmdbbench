#!/usr/bin/env bash
# inner.sh: build both trees once, then alternate the Issue5596 test class N times per tree (phase 1: free CPUs; phase 2: one CPU, like a starved CI runner)
set -u; D=$HOME/build-scratch/i5596; N=${N:-20}
cutoff() { h=$(date +%H%M); [ "$h" -ge 0130 ] && [ "$h" -lt 0700 ]; }
if cutoff; then echo "LATE start $(date)" > $D/late; exit 3; fi
T="ee04bd202a 4561131188"
dk() { # dk TREE CPUSET LOG ARGS...
  s=$1; cs=$2; log=$3; shift 3; W=$HOME/build-scratch/wt-$s; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
  docker run --rm -m 5g ${cs:+--cpuset-cpus=$cs} --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
    maven:3.9-eclipse-temurin-21 mvn -B "$@" > $log 2>&1
}
for s in $T; do echo "build $s $(date +%T)"; dk $s "" $D/build-$s.log -q -DskipTests -Dmaven.javadoc.skip=true -pl engine -am test-compile || { echo "BUILD FAILED $s"; exit 1; }; done
SF="-pl engine -am -Dtest=Issue5596MergeCoverageTest -Dsurefire.failIfNoSpecifiedTests=false -DargLine= -Djacoco.skip=true"
for phase in free one; do
  cs=""; [ $phase = one ] && cs=5
  for i in $(seq 1 $N); do for s in $T; do
    L=$D/run-$phase-$s-$i.log; dk $s "$cs" $L surefire:test $SF
    echo "$phase $s $i $(grep -m1 'Tests run:.*Issue5596\|Tests run: [0-9]*, Failures.*in com.arcadedb.graph.Issue5596' $L | sed 's/.*Tests run/Tests run/' | cut -c1-100) | $(grep -c 'aCleanAppendConflictIsStillMerged.*FAIL' $L) cleanfail" >> $D/results.txt
  done; done
done
date > $D/.done
