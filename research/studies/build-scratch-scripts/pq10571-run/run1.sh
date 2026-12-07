#!/usr/bin/env bash
# usage: run1.sh <stage-name> <mvn args...>  (docker, engine -am), log to pq10571-run/<stage>.log, marker <stage>.done
W=$BUILD_SCRATCH/pq10571-wt; R=$BUILD_SCRATCH/pq10571-run; N=$1; shift; rm -f $R/$N.done
docker run --rm --name pq10571-$N --cpuset-cpus 4-15 -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
  -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" -v $R/home:/tmp/h -v "$HOME/.m2":/tmp/h/.m2 -v $W:/src -w /src \
  maven:3.9-eclipse-temurin-21 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -Dsurefire.failIfNoSpecifiedTests=false "$@" > $R/$N.log 2>&1
echo "rc=$?" > $R/$N.done
