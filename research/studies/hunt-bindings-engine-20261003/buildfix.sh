#!/usr/bin/env bash
# buildfix.sh N CLASS: restores the pristine tree in ~/build-scratch/wt-fix-hbe, applies the change for draft N alone, builds the engine
# (maven container, cores 12-15), saves the diff as fixonly-N.patch, and runs repro/CLASS.java on JDK 25 and 21 against that jar.
N=$1; C=$2; HERE="$(cd "$(dirname "$0")" && pwd)"; W=~/build-scratch/wt-fix-hbe; G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
git -C $W checkout -q -- . && python3 $HERE/apply_fix.py $N || exit 1
git -C $W diff > $HERE/fixonly-$N.patch
rm -f $W/engine/target/arcadedb-engine-*.jar
docker run --rm --name huntbj-build-fix$N --user $(id -u):$(id -g) --cpuset-cpus 12-15 -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > ~/build-scratch/hunt-bindings-java/build-fixonly-$N.log 2>&1
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$j" ] || { echo "fixonly-$N BUILD FAILED"; exit 1; }
L=~/build-scratch/hunt-bindings-java/lib-fixonly-$N; rm -rf $L; mkdir -p $L; cp ~/build-scratch/hunt-schema/lib-cecb/*.jar $L/; cp "$j" $L/arcadedb-engine-26.10.1-SNAPSHOT.jar
for J in 25 21; do ERRFILE=$HERE/out/$C-fixonly-jdk$J.err $HERE/run.sh $HERE/repro/$C.java $L $J > $HERE/out/$C-fixonly-jdk$J.txt; done
echo "fixonly-$N done: $(wc -l < $HERE/out/$C-fixonly-jdk25.txt) lines"
