#!/usr/bin/env bash
# run-class.sh CLASS [image] [jdk] [cpus] [args...]: one probe class on disk (~/build-scratch); ENGINE_JAR / INTEGRATION_JAR swap jars; JOPTS.
CLASS=$1; IMG=${2:-arcadedb-snap:cb43e1e062}; JDK=${3:-25}; CPUS=${4:-4-15}; shift 4 2>/dev/null
cd "$(dirname "$0")"; T=$(mktemp -d ~/build-scratch/run-$CLASS-XXXXXX); mkdir -p "$T/lib" "$T/cls" "$T/disk"; cp ./*.java "$T/"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." "$T/lib/" >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f "$T"/lib/arcadedb-engine-*.jar "$T"/lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" "$T/lib/"; }
[ -n "$INTEGRATION_JAR" ] && { rm -f "$T"/lib/arcadedb-integration-*.jar; cp "$INTEGRATION_JAR" "$T/lib/"; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 8g -e HOME=/w -v $T:/w -v $T/disk:/disk -w /w eclipse-temurin:$JDK-jdk"; [ -n "$HOSTTZ" ] && RUN="${RUN/docker run/docker run -e TZ=$HOSTTZ}"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls $CLASS.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx6g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' $CLASS /disk/db "$@" 2>&1 \
  | grep -E 'RESULT|Exception|Error' | head -2000
rm -rf "$T"
