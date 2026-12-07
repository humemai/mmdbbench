#!/usr/bin/env bash
# bisect-test.sh: git bisect run step for draft 4's regression (417314c18 old: with the inferred INTEGER index,
# WHERE n.x < 2.7 returns ids 2 and 3; 66541f57d9 new: none). Builds the engine at the checked-out commit in
# ~/build-scratch/wt-bisect, runs IndexInferredType on JDK 25 with jars-66541f57d9 and that engine,
# exit 0 = old, 1 = new, 125 = skip (build failed or no answer).
W=~/build-scratch/wt-bisect; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-cypher-20261003; L=~/build-scratch/lib-bisect-cy
S=$(git -C $W rev-parse --short=10 HEAD); G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/build-bisect-cy-$S.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "$S BUILD FAILED" | tee -a $N/bisect.log; exit 125; }
rm -rf $L; cp -r ~/build-scratch/jars-66541f57d9 $L; cp "$j" $L/arcadedb-engine-26.10.1-SNAPSHOT.jar
line=$($N/run.sh $N/IndexInferredType.java $L 25 | awk '/^-- CREATE INDEX FOR \(n:A\)/{p=1} p && /WHERE n.x < 2.7/{print; exit}')
echo "$S $line" | tee -a $N/bisect.log
case "$line" in
  *'->  [{"id":2}, {"id":3}]') exit 0 ;;
  *'->  []') exit 1 ;;
  *) exit 125 ;;
esac
