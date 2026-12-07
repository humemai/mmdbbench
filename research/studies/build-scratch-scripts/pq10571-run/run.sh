#!/usr/bin/env bash
# PR #10571 follow-up: engine + ha-raft tests in docker, in two stages. Writes stage logs and a .done marker with the exit code.
W=$BUILD_SCRATCH/pq10571-wt; R=$BUILD_SCRATCH/pq10571-run
rm -f $R/.done; : > $R/stage1.log; : > $R/stage2.log
run() { docker run --rm --name pq10571-$1 --cpuset-cpus 4-15 -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
  -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" -v $R/home:/tmp/h -v "$HOME/.m2":/tmp/h/.m2 -v $W:/src -w /src \
  maven:3.9-eclipse-temurin-21 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -Dsurefire.failIfNoSpecifiedTests=false "${@:2}" ; }
run s1 -pl engine,ha-raft -am test -DskipITs \
  -Dtest='Issue10568ProductReopenOrdinalMapTest,Issue9796*,Issue9917*,LSMVectorIndexOrdinalMapFileTest,Issue9751*,Issue9638*' > $R/stage1.log 2>&1
rc1=$?
run s2 -pl engine -am test -DskipITs -Dgroups=vector > $R/stage2.log 2>&1
rc2=$?
echo "stage1=$rc1 stage2=$rc2 at $(date +%T)" > $R/.done
