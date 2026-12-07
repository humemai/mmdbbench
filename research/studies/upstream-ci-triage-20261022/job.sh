#!/usr/bin/env bash
# job.sh NAME ROUNDS PL TESTS MODE TREE...: alternate TREEs (worktrees $BUILD_SCRATCH/tri/NAME-TREE) ROUNDS times, run TESTS in module PL; MODE=ut (surefire) or it (failsafe)
# started under quiet_build.sh (NEED_GB=6 JOB_MEM_GB=6); each mvn runs in docker temurin-21 with -m 5g. Writes summary.tsv and a .done marker.
set -u
NAME=$1; ROUNDS=$2; PL=$3; TESTS=$4; MODE=$5; shift 5
OUT=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/upstream-ci-triage-20261022; mkdir -p $OUT/logs
for r in $(seq 1 $ROUNDS); do
  for t in "$@"; do
    W=$BUILD_SCRATCH/tri/$NAME-$t; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
    if [ $MODE = ut ]; then GOALS="test -Dtest=$TESTS"; else GOALS="verify -Dtest=NoSuchTest -DskipITs=false -Dit.test=$TESTS -Dfailsafe.failIfNoSpecifiedTests=false"; fi
    L=$OUT/logs/$NAME-$t-$r.log
    timeout 3000 docker run --rm -m 5g --memory-swap 5g --cpuset-cpus 4-15 --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" \
      -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W maven:3.9-eclipse-temurin-21 \
      ./mvnw -B -pl $PL -am $GOALS -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.rerunFailingTestsCount=0 -Dfailsafe.rerunFailingTestsCount=0 -DfailIfNoTests=false > $L 2>&1
    ec=$?
    ran=$(grep -E "Tests run:.* -- in " $L | sed -E 's/.*Tests run: ([0-9]+), Failures: ([0-9]+), Errors: ([0-9]+).* -- in (.*)/\4=\1r\2f\3e/' | tr '\n' ' ')
    bad=$(grep -E "<<< (FAILURE|ERROR)!$" $L | grep -v "Tests run" | sed -E 's/.*\] (com[^ ]*) --.*/\1/' | tr '\n' ' ')
    printf '%s\t%s\t%s\texit=%s\t%s\tFAILED: %s\n' "$NAME" "$t" "$r" "$ec" "$ran" "$bad" >> $OUT/summary.tsv
    gzip -f $L
  done
done
date > $OUT/$NAME.done
