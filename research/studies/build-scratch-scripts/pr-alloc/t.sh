#!/usr/bin/env bash
# t.sh JDK: tests of the two alloc PRs on one JDK, sequentially, in docker (cores inherited from quiet_build's taskset)
J=$1; H=$HOME/build-scratch; O=$H/pr-alloc
S1='Issue10654*,PageManager*Test,*LSMTree*Test,LSM*Test,*BloomFilter*Test,*UniqueIndex*Test,*PageId*Test'
S2='Issue10655*,*Positional*Test,Issue8434*,Issue9046*,Issue9339*,Issue9925*,Issue10169*,QueryTest,SQLScriptTest,*Parameter*Test,InsertStatementExecutionTest,UpdateMergeTest,MaxMinFromIndexTest'
for p in "pageid|$S1" "posparam|$S2"; do n=${p%%|*}; T=${p#*|}; W=$H/wt-pr-$n
  docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${HEAVY_CPUS:-4,5,8-15} -m 5g -e HOME=/w/.home -v "$W":/w -v ~/.m2:/w/.home/.m2 -w /w maven:3.9-eclipse-temurin-$J \
    mvn -B -pl engine test -Dtest="$T" -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.buildNumber.skip=true -DbuildNumber=local -Dmaven.javadoc.skip=true -DargLine="-Xmx3g" > $O/test-$n-jdk$J.log 2>&1
  echo "exit $?" >> $O/test-$n-jdk$J.log
done
date -Is > $O/test-done-jdk$J
