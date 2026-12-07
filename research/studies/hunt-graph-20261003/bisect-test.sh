#!/usr/bin/env bash
# bisect-test.sh: git bisect run step for draft 2's regression (417314c18 old: with a SYNCHRONOUS view the filtered count is 2;
# 42c57c28d1 new: 1). Builds the engine at the checked-out commit in ~/build-scratch/wt-bisect, runs ReusedRidCount on JDK 25
# with lib-42c's jars and that engine, exit 0 = old, 1 = new, 125 = skip (build failed or no answer).
W=~/build-scratch/wt-bisect; H=~/build-scratch/hunt-graph; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-graph-20261003
S=$(git -C $W rev-parse --short=10 HEAD); G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/build-bisect-$S.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "$S BUILD FAILED"; exit 125; }
rm -rf $H/lib-bisect; cp -r $H/lib-42c $H/lib-bisect; cp "$j" $H/lib-bisect/arcadedb-engine-26.10.1-SNAPSHOT.jar
line=$($N/run-draft.sh ReusedRidCount bisect 25 | grep "^with view")
echo "$S $line" | tee -a $N/bisect.log
case "$line" in
  *"WHERE y.age > 15 count(*) 2"*) exit 0 ;;
  *"WHERE y.age > 15 count(*) 1"*) exit 1 ;;
  *) exit 125 ;;
esac
