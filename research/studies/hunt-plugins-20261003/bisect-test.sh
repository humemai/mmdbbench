#!/usr/bin/env bash
# bisect-test.sh: git bisect run step for the SQL "<>" null change (26.9.1: WHERE age <> 30 returns ids 2 3 4; main: 2).
# Builds the engine at the checked-out commit in ~/build-scratch/wt-bisect-plugins on cores 8-11, runs sql/SqlNotEqualNull.java on JDK 25
# with the lib-b22b jars plus that engine jar. exit 0 = old (2 3 4), 1 = new (2), 125 = skip.
W=~/build-scratch/wt-bisect-plugins; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-plugins-20261003; L=~/build-scratch/lib-bisect-plugins
S=$(git -C $W rev-parse --short=10 HEAD); G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
docker run --rm --cpuset-cpus 8-11 -m 8g --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/hunt-plugins/build-bisect-$S.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "$S BUILD FAILED" | tee -a $N/out/bisect-sqlne.log; exit 125; }
rm -rf $L; cp -r ~/build-scratch/hunt-schema/lib-b22b $L; cp "$j" $L/arcadedb-engine-26.10.1-SNAPSHOT.jar
line=$($N/run.sh $N/sql/SqlNotEqualNull.java $L 25 2>&1 | grep "WHERE age <> 30 ")
echo "$S $line" | tee -a $N/out/bisect-sqlne.log
case "$line" in
  *'-> id 2 3 4') exit 0 ;;
  *'-> id 2') exit 1 ;;
  *) exit 125 ;;
esac
