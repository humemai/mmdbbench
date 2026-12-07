#!/usr/bin/env bash
# runtests.sh WORKTREE TESTS: the named engine tests on the working tree of an upstream worktree (JDK 21 docker maven, nothing timed). Run ONLY behind tools/quiet_build.sh:
#   HEAVY_CPUS=8-13 NEED_GB=9 JOB_MEM_GB=10 bash ../../tools/quiet_build.sh bash runtests.sh ~/build-scratch/wt-up-10683 'Issue10683*,CypherDynamicLabel*'
# Container -m 8g (MAVEN_OPTS -Xmx3g, surefire forks inside it), cores 8-13; plus 1 GB for the docker client. Log: WORKTREE/../uptests-<name>.log
set -u
W=$(cd "${1:?worktree}" && pwd); TESTS=${2:?tests}; N=$(basename "$W"); V=$HOME/build-scratch/uptests-home; mkdir -p "$V"; LOG=$HOME/build-scratch/uptests-$N.log
G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
docker run --rm --name uptests-$N --cpuset-cpus "${CPUSET:-8-13}" -m 7g --memory-swap 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \
  -v "$V:/tmp/h" -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" \
  maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -B -Dmaven.javadoc.skip=true -pl engine -am test -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dtest="$TESTS" > "$LOG" 2>&1
rc=$?
{ echo "worktree $W commit $(git -C "$W" rev-parse HEAD) rc=$rc"; grep -E "Tests run:.*Fail" "$LOG" | tail -3; grep -E "BUILD|FAIL|ERROR\] +[A-Za-z]" "$LOG" | head -12; } | tee "$LOG.summary"; exit $rc
