#!/usr/bin/env bash
# REMOVE WHEN: the #10546 verification comment of 2026-10-22 is posted. usage: pr10546-tests.sh SHA10 (worktree ~/build-scratch/wt-SHA10)
# Runs the PR's four new test classes (engine + server) in maven:3.9 JDK 21, cores 12-15, behind quiet_build.sh -> ~/build-scratch/pr10546-tests-SHA10.log
S=$1; W=~/build-scratch/wt-$S; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
NEED_GB=${NEED_GB:-6} $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh \
docker run --rm --name pr10546-tests-$S --cpuset-cpus 12-15 -m 8g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -B -pl engine -am -Dtest='Issue10541IndexedOperandKindTest,Issue10537TypeCreationOneSchemaEntryTest,Issue10535UserMutationPersistBeforePublishTest,Issue10535DefaultDatabaseCredentialsTest,Issue10537AsyncBarrierUnderQuiescenceTest,Issue10541BinaryComparatorDateAgainstNonTemporalTest' -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false test > ~/build-scratch/pr10546-tests-$S-2.log 2>&1
echo "mvn rc=$?"
