#!/usr/bin/env bash
# usage: jar_job.sh NAME COMMIT : engine jar + runtime deps of COMMIT (from the worktree repo), JDK 21 docker maven, -Dmaven.test.skip -> ~/build-scratch/jars-p10656-NAME (done-line: logs/jar-NAME.done)
set -u
NAME=$1; C=$2; W=$BUILD_SCRATCH/wt-10656-varint; N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10656-varint-20261026; L=$N/logs
SRC=$HOME/build-scratch/p10656-jsrc-$NAME; H=$HOME/build-scratch/p10656-jhome-$NAME; OUT=$HOME/build-scratch/jars-p10656-$NAME
rm -rf $SRC $H $OUT; mkdir -p $SRC $H $OUT/arcadedb-lib; F=$(git -C $W rev-parse $C); git -C $W archive $F | tar -x -C $SRC
docker run --rm --name p10656-jar-$NAME --cpuset-cpus ${HEAVY_CPUS:-8-15} -m 6g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
  maven:3.9-eclipse-temurin-21 nice -n 10 bash -c "./mvnw -B -q -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber=$F -Dmaven.test.skip=true -pl engine -am package && ./mvnw -B -q -pl engine dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=/src/libdeps" > $L/jar-$NAME.log 2>&1
e=$(ls $SRC/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
if [ -n "$e" ]; then cp $SRC/libdeps/*.jar $OUT/arcadedb-lib/; cp $e $OUT/arcadedb-lib/; { echo "$F $NAME"; sha256sum $OUT/arcadedb-lib/arcadedb-engine-*.jar; } > $OUT/BUILD-INFO.txt; echo "jar $NAME ok $F" > $L/jar-$NAME.done
else echo "jar $NAME FAILED" > $L/jar-$NAME.done; fi
rm -rf $SRC
