#!/usr/bin/env bash
# build the engine jar of the prototype worktree (two one-line allocation fixes) like alloc-10582/run.sh does, put it into a copy of the d8ea9ec589 lib dir
set -u; H=$HOME/build-scratch; W=$H/wt-alloc-proto; A=$H/alloc-proto-out; mkdir -p $A; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
docker run --rm -m 6g --cpuset-cpus 4,5,8-15 --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -v $A:$A -w $W \
  maven:3.9-eclipse-temurin-21 bash -c "./mvnw -q -B -DskipTests -pl engine -am package > $A/build.log 2>&1"
j=$(ls $W/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1)
rm -rf $H/jars-proto-alloc; mkdir -p $H/jars-proto-alloc; cp -r $H/jars-d8ea9ec589/arcadedb-lib $H/jars-proto-alloc/; cp "$j" $H/jars-proto-alloc/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar
echo built "$j" > $A/done
