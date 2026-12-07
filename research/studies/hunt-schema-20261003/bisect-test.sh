#!/usr/bin/env bash
# bisect-test.sh: git bisect run step for the Cypher half of draft 9 (417314c18 old: with an index on the declared
# INTEGER n.i, WHERE n.i < 12.5 returns [11, 12]; cecb369df9 new: [11]). Builds the engine at the checked-out commit in
# ~/build-scratch/wt-bisect-schema, runs repro/IntegerIndexFractionalOperand on JDK 25 with lib-cecb and that engine,
# exit 0 = old, 1 = new, 125 = skip (build failed or no answer).
W=~/build-scratch/wt-bisect-schema; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-schema-20261003; L=~/build-scratch/hunt-schema/lib-bisect
S=$(git -C $W rev-parse --short=10 HEAD); G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
rm -f $W/engine/target/arcadedb-engine-*.jar
docker run --rm --name huntschema-build-$S --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/hunt-schema/build-bisect-$S.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "$S BUILD FAILED" | tee -a $N/bisect.log; exit 125; }
rm -rf $L; mkdir -p $L; cp ~/build-scratch/hunt-schema/lib-cecb/*.jar $L/; cp "$j" $L/arcadedb-engine-26.10.1-SNAPSHOT.jar
line=$($N/run.sh $N/repro/IntegerIndexFractionalOperand.java $L 25 | grep "WHERE n.i < 12.5")
echo "$S $line" | tee -a $N/bisect.log
case "$line" in
  *'index [11, 12]'*) exit 0 ;;
  *'index [11] '*) exit 1 ;;
  *) exit 125 ;;
esac
