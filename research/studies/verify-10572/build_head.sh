#!/usr/bin/env bash
# REMOVE WHEN: the verification comment for ArcadeData/arcadedb#10572 is posted or dropped.
# build_head.sh SHA: git archive of SHA (no checkout), Maven in docker (cores 12-15, tests skipped) for the engine only, then ~/build-scratch/jars-SHA10 = copy of jars-564fcc964f (the merge base build) with the engine jar replaced. Run behind quiet_build.sh.
S=${1:?sha}; S10=${S:0:10}; R=~/repos/humemai/arcadedb-embedded-python; H=$(cd "$(dirname "$0")" && pwd)
W=~/build-scratch/src-$S10; rm -rf $W; mkdir -p $W; git -C $R archive $S | tar -x -C $W || exit 1
# buildnumber-maven-plugin needs a git repository: a throwaway one inside the extracted copy (the main worktree is untouched)
(cd $W && git init -q && git add -A && git -c user.name=v -c user.email=v@v commit -q -m "archive of $S") || exit 1
docker run --rm --name v10572-mvn-$S10 --cpuset-cpus 12-15 -m 6g --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" -v ~/.m2:/tmp/h/.m2 -v $W:$W -w $W \
  maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -q -B -DskipTests -pl engine -am package > $H/logs/build-$S10.log 2>&1
echo "mvn rc=$?"
J=~/build-scratch/jars-$S10; rm -rf $J; mkdir -p $J; cp -rL ~/build-scratch/jars-564fcc964f/arcadedb-lib $J/arcadedb-lib
j=$(ls $W/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc|shaded' | head -1); [ -n "$j" ] && cp "$j" $J/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar && echo "engine ok" || echo "engine NOT BUILT"
python3 - $J/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar <<PY
import sys,zipfile
z=zipfile.ZipFile(sys.argv[1]); print("marker StatementSavepoint class:", "com/arcadedb/database/StatementSavepoint.class" in z.namelist())
PY
echo "$S (engine only; other jars from 564fcc964f)" > $J/BUILD-INFO.txt
touch $H/logs/build-$S10.done
