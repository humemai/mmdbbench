#!/bin/bash
# git bisect run step: build the engine at HEAD of this worktree, run HalloweenSmall, good = every row changed once.
# A merge commit stamps its PR head as the build number, so the stamp may name HEAD or one of its parents.
B=~/build-scratch/bisect-hw; R=~/repos/humemai/arcadedb-embedded-python; H=$(git -C $B rev-parse --short=10 HEAD)
OK_STAMPS=$(git -C $B rev-list --parents -n1 HEAD | tr ' ' '\n' | cut -c1-10 | paste -sd'|')
G=$(git -C $B rev-parse --path-format=absolute --git-common-dir)
rm -rf $B/engine/target
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $B:$B -v $G:$G -w $B maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/bisect-hw-$H.build.out 2>&1
J=$(ls $B/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -v -- '-sources\|-tests' | head -1)
[ -z "$J" ] && { echo "$H SKIP build failed" >> ~/build-scratch/bisect-hw.log; exit 125; }
cp "$J" ~/build-scratch/engine-bisect.jar; rm -rf $B/engine/target
OUT=$(cd $R/.notes/bench/repros/halloween && ENGINE_JAR=$HOME/build-scratch/engine-bisect.jar timeout 600 ./run-small.sh arcadedata/arcadedb:26.9.1 25 4-15 | grep -E "RESULT (engine|returned)")
echo "$H $(echo "$OUT" | tr '\n' ' ' | cut -c1-260)" >> ~/build-scratch/bisect-hw.log
echo "$OUT" | grep -qE "SNAPSHOT ($OK_STAMPS)" || { echo "$H SKIP engine stamp is not HEAD or a parent ($OK_STAMPS)" >> ~/build-scratch/bisect-hw.log; exit 125; }
echo "$OUT" | grep -q "more than once 0," && { echo "$H GOOD" >> ~/build-scratch/bisect-hw.log; exit 0; }
echo "$OUT" | grep -q "more than once [1-9]" && { echo "$H BAD" >> ~/build-scratch/bisect-hw.log; exit 1; }
exit 125
