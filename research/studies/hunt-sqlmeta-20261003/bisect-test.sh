#!/usr/bin/env bash
# bisect-test.sh REPRO.java BAD_REGEX GOOD_REGEX LABEL: one `git bisect run` step. Builds the engine at the commit checked out in
# ~/build-scratch/wt-bisect-sqlmeta (maven container, as build-engine.sh does), swaps it into a copy of lib-cecb (no ha-raft jar),
# runs REPRO on JDK 25 and greps its output. exit 0 = good (GOOD_REGEX), 1 = bad (BAD_REGEX), 125 = skip (build failed or no match).
REPRO=$(readlink -f "$1"); BAD=$2; GOOD=$3; LABEL=$4
W=~/build-scratch/wt-bisect-sqlmeta; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-sqlmeta-20261003; L=~/build-scratch/hunt-sqlmeta/lib-bisect
S=$(git -C $W rev-parse --short=10 HEAD); G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
rm -f $W/engine/target/arcadedb-engine-*.jar
docker run --rm --name huntsqlmeta-build-$S --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/hunt-sqlmeta/build-bisect-$S.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "$S BUILD FAILED" | tee -a $N/out/bisect-$LABEL.log; exit 125; }
rm -rf $L; mkdir -p $L; cp ~/build-scratch/hunt-schema/lib-cecb/*.jar $L/; cp "$j" $L/arcadedb-engine-26.10.1-SNAPSHOT.jar
out=$(cd $N && ./run.sh $REPRO $L 25 2>&1)
echo "$S $(echo "$out" | head -1 | cut -c1-80) :: $(echo "$out" | grep -E "$BAD|$GOOD" | head -2 | tr '\n' '|' | cut -c1-200)" | tee -a $N/out/bisect-$LABEL.log
if echo "$out" | grep -qE "$BAD"; then exit 1; elif echo "$out" | grep -qE "$GOOD"; then exit 0; else exit 125; fi
