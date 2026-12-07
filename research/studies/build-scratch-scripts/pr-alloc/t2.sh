#!/usr/bin/env bash
# t2.sh: the #10655 test class only, JDK 21 then 25, after the CodeRabbit nitpick fix
H=$HOME/build-scratch; W=$H/wt-pr-posparam; O=$H/pr-alloc
for J in 21 25; do
  docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${HEAVY_CPUS:-4,5,8-15} -m 5g -e HOME=/w/.home -v "$W":/w -v ~/.m2:/w/.home/.m2 -w /w maven:3.9-eclipse-temurin-$J \
    mvn -B -pl engine test -Dtest='Issue10655*' -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.buildNumber.skip=true -DbuildNumber=local -Dmaven.javadoc.skip=true -DargLine="-Xmx2g" > $O/test2-posparam-jdk$J.log 2>&1
  echo "exit $?" >> $O/test2-posparam-jdk$J.log
done
