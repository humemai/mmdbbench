#!/usr/bin/env bash
# build base and fix engine jars, then measure allocation per row (3 runs each + a JFR run each). markers: alloc.done
set -u; H=$HOME/build-scratch; A=$H/alloc-10582; cd $A; rm -f alloc.done; : > run.out
for v in base fix; do
  W=$H/wt-10582; [ $v = base ] && W=$H/wt-10582-base
  G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
  docker run --rm -m 6g --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -v $A:$A -w $W \
    maven:3.9-eclipse-temurin-21 bash -c "./mvnw -q -B -DskipTests -pl engine -am package > $A/build-$v.log 2>&1 && ./mvnw -q -B -pl engine dependency:build-classpath -Dmdep.outputFile=$A/cp-$v.txt -Dmdep.includeScope=runtime >> $A/build-$v.log 2>&1"
  j=$(ls $W/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1); cp "$j" $A/engine-$v.jar
  mkdir -p $A/cls-$v
  docker run --rm --user $(id -u):$(id -g) -v $A:$A -w $A maven:3.9-eclipse-temurin-21 bash -c "javac -cp $A/engine-$v.jar:\$(cat $A/cp-$v.txt) -d $A/cls-$v Alloc10582.java"
  for i in 1 2 3; do
    docker run --rm -m 3g --cpuset-cpus 4-9 -v $A:$A -v ~/.m2:/m2:ro -w $A maven:3.9-eclipse-temurin-21 bash -c "java -XX:+UseSerialGC -Xmx1g -Xmn256m -cp $A/cls-$v:$A/engine-$v.jar:\$(cat $A/cp-$v.txt | sed 's#/tmp/h/.m2#/m2#g') Alloc10582 200000" 2>&1 | grep RESULT | sed "s/^/$v run$i /" >> run.out
  done
  docker run --rm -m 3g --cpuset-cpus 4-9 --user $(id -u):$(id -g) -v $A:$A -v ~/.m2:/m2:ro -w $A maven:3.9-eclipse-temurin-21 bash -c "java -XX:+UseSerialGC -Xmx1g -Xmn256m -XX:StartFlightRecording=filename=$A/$v.jfr,settings=profile -cp $A/cls-$v:$A/engine-$v.jar:\$(cat $A/cp-$v.txt | sed 's#/tmp/h/.m2#/m2#g') Alloc10582 200000" > jfr-$v.log 2>&1
  docker run --rm -v $A:$A -v $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/alloc-10582:$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/alloc-10582:ro -w $A maven:3.9-eclipse-temurin-21 python3 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/alloc-10582/jfrshare.py $A/$v.jfr > share-$v.txt 2>&1 || docker run --rm -v $A:$A -w $A maven:3.9-eclipse-temurin-21 bash -c "which python3 || echo nopython" >> share-$v.txt
done
date -Is > alloc.done
