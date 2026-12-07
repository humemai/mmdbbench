#!/usr/bin/env bash
# bisect-test9.sh: for `git bisect run` in ~/build-scratch/wt-bisect-hbe (first-parent history 417314c18..cecb369df9).
# Builds the engine at HEAD in the maven container (cores 12-15), runs repro/ReadAfterClose.java on JDK 25 with that engine jar and the
# lib-cecb dependencies, and reads the line "lazy scan: next().getProperty("name")".
# exit 0 = old behavior (throws DatabaseIsClosedException), 1 = new behavior (returns null), 125 = skip (build failed or no answer).
W=~/build-scratch/wt-bisect-hbe; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-bindings-engine-20261003; L=~/build-scratch/hunt-bindings-java/lib-bisect9
S=$(git -C $W rev-parse --short=10 HEAD); G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
rm -f $W/engine/target/arcadedb-engine-*.jar
docker run --rm --name huntbj-build-$S --user $(id -u):$(id -g) --cpuset-cpus 12-15 -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/hunt-bindings-java/build-bisect9-$S.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "$S BUILD FAILED" | tee -a $N/out/bisect-9.log; exit 125; }
rm -rf $L; mkdir -p $L; cp ~/build-scratch/hunt-schema/lib-cecb/*.jar $L/; cp "$j" $L/arcadedb-engine-26.10.1-SNAPSHOT.jar
line=$($N/run.sh $N/repro/ReadAfterClose.java $L 25 | grep 'lazy scan: next().getProperty')
echo "$S $line" | tee -a $N/out/bisect-9.log
case "$line" in
  *'-> throws com.arcadedb.exception.DatabaseIsClosedException'*) exit 0 ;;
  *'-> null') exit 1 ;;
  *) exit 125 ;;
esac
