#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. build_jars.sh SHA: worktree of SHA, Maven (docker, cores 12-15, skip tests) for engine/server and the wire-protocol modules, then ~/build-scratch/jars-SHA = copy of jars-7f65a6e642 with those jars replaced. Run behind quiet_build.sh.
S=${1:?sha}; cd ~/repos/humemai/arcadedb-embedded-python
W=~/build-scratch/wt-$S; [ -d $W ] || git worktree add -q --detach $W $S || exit 1
G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
docker run --rm --name hunt-7f65-mvn-$S --cpuset-cpus 12-15 -m 6g --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W \
  maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -q -B -DskipTests -pl server,postgresw,redisw,mongodbw,bolt,mcp,grpcw -am package > ~/build-scratch/build-$S-hunt.log 2>&1
echo "mvn rc=$?"
J=~/build-scratch/jars-$S; rm -rf $J; mkdir -p $J; cp -rL ~/build-scratch/jars-7f65a6e642/arcadedb-lib $J/arcadedb-lib
for m in engine server mcp; do j=$(ls $W/$m/target/arcadedb-$m-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc|shaded' | head -1); [ -n "$j" ] && cp "$j" $J/arcadedb-lib/arcadedb-$m-26.11.1-SNAPSHOT.jar && echo "$m ok" || echo "$m NOT BUILT"; done
for m in bolt grpcw mongodbw postgresw redisw; do j=$(ls $W/$m/target/arcadedb-$m-*-shaded.jar 2>/dev/null | head -1); [ -n "$j" ] && cp "$j" $J/arcadedb-lib/arcadedb-$m-26.11.1-SNAPSHOT-shaded.jar && echo "$m ok" || echo "$m NOT BUILT"; done
echo "$S" > $J/BUILD-INFO.txt
touch ~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/fresh-code-7f65a6e642-20261022/out/build-$S.done
