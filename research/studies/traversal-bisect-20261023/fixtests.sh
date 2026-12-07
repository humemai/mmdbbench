#!/usr/bin/env bash
# REMOVE WHEN: the traversecost regression of mini stage qMA04 is bisected, filed (or ruled out) and verified (README in this folder).
# fixtests.sh SHA10: the #10458 tests and the traversal tests on the engine of one commit (JDK 21 docker maven, git archive of the commit, nothing timed). Run ONLY behind tools/quiet_build.sh:
#   NEED_GB=9 JOB_MEM_GB=10 bash ../../tools/quiet_build.sh bash fixtests.sh 1a84be32b3
# Container -m 8g (MAVEN_OPTS -Xmx3g, surefire forks inside it), cores 8-13; plus 1 GB for git/tar/docker client. Output: logs-fixtests/SHA10.log, .summary; source tree ~/build-scratch/tb-tests/src-SHA10.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
S=${1:?sha10}; FULL=$(git -C "$REPO" rev-parse --verify "$S^{commit}") || exit 1; V=$HOME/build-scratch/tb-tests; SRC=$V/src-$S; LD=$H/logs-fixtests; mkdir -p "$LD" "$V/home"; rm -rf "$SRC"; mkdir -p "$SRC"
git -C "$REPO" archive "$FULL" | tar -x -C "$SRC"
TESTS='Issue10149*,Issue10148*,Issue10463*,Issue10062*,Issue10548*,GhostEdgeReporterTest,Issue5694*,Issue5725*,BoundedBreadthFirstSearchTest,PatternPredicateGhostEdgeTest,AlgoGhostEdgeTest,SQLFunctionMoveGhostEdgeTest,*VarLength*,*VariableLength*,*Traverser*,*BreadthFirst*,*DepthFirst*,*ShortestPath*,*PathReachability*'
docker run --rm --name tbtests-$S --cpuset-cpus 8-13 -m 8g --memory-swap 8g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v "$V/home:/tmp/h" -v "$HOME/.m2:/tmp/h/.m2" -v "$SRC:/src" -w /src \
  maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber="$FULL" -pl engine -am test \
  -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dtest="$TESTS" > "$LD/$S.log" 2>&1
rc=$?
{ echo "commit $FULL rc=$rc"; grep -E "^\[(INFO|WARNING|ERROR)\] Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$" "$LD/$S.log" | tail -1; grep -E "BUILD|FAIL|ERROR\] +[A-Za-z]" "$LD/$S.log" | head -12; } > "$LD/$S.summary"
cat "$LD/$S.summary"; exit $rc
