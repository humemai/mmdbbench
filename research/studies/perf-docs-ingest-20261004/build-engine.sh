#!/usr/bin/env bash
# build-engine.sh SHA: the engine jar at SHA, over a copy of lib-ce10 (HA-free) -> ~/build-scratch/perf-docs/lib-SHA
# Source from `git archive` (no worktree, nothing written to the repo), maven offline from ~/.m2, cores 4-5.
# The archive has no .git, so the buildnumber plugin is skipped and the full SHA is passed as buildNumber.
S=${1:?sha}; FULL=$(git -C ~/repos/humemai/arcadedb-embedded-python rev-parse "$S^{commit}") || exit 1; S=${FULL:0:10}
B=~/build-scratch/perf-docs; SRC=$B/src-$S; L=$B/lib-$S
rm -rf "$SRC"; mkdir -p "$SRC"
git -C ~/repos/humemai/arcadedb-embedded-python archive "$S" | tar -x -C "$SRC"
docker run --rm --name perfdocs-build-$S --cpuset-cpus 4-5 -m 4g --user $(id -u):$(id -g) -e HOME=/tmp/h \
  -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" -v ~/.m2:/tmp/h/.m2 -v "$SRC":/src -w /src \
  maven:3.9-eclipse-temurin-21 ./mvnw -o -q -B -DskipTests -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber=$FULL -pl engine -am package > $B/build-$S.log 2>&1
echo "mvn rc=$?"
j=$(ls "$SRC"/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc|shaded' | head -1)
[ -n "$j" ] || { echo "engine NOT BUILT, see $B/build-$S.log"; tail -20 $B/build-$S.log; exit 1; }
rm -rf "$L"; cp -r ~/build-scratch/hunt-schema/lib-ce10 "$L"
cp "$j" "$L"/arcadedb-engine-26.10.1-SNAPSHOT.jar
echo "lib $L: $(unzip -p $L/arcadedb-engine-26.10.1-SNAPSHOT.jar com/arcadedb/arcadedb.properties | grep buildNumber)"
rm -rf "$SRC"
