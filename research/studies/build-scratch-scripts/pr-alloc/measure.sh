#!/usr/bin/env bash
# measure.sh: build each PR branch's engine jar, run the alloc-rank harness on it (untimed bytes, JDK 21)
H=$HOME/build-scratch; R=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/alloc-rank-20261023; O=$H/pr-alloc
for n in pageid posparam; do W=$H/wt-pr-$n; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
  docker run --rm -m 6g --cpuset-cpus ${HEAVY_CPUS:-4,5,8-15} --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -v $O:$O -w $W \
    maven:3.9-eclipse-temurin-21 bash -c "./mvnw -q -B -DskipTests -Dmaven.buildNumber.skip=true -DbuildNumber=local -pl engine -am package > $O/build-$n.log 2>&1"
  j=$(ls $W/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1)
  rm -rf $H/jars-pr-$n; mkdir -p $H/jars-pr-$n; cp -r $H/jars-d8ea9ec589/arcadedb-lib $H/jars-pr-$n/; cp "$j" $H/jars-pr-$n/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar
  echo "built $j" > $O/built-$n
  ( cd $R && OUT=$R/out-pr-$n ./run.sh pr-$n )
done
date -Is > $O/measure-done
