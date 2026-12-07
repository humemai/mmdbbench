#!/usr/bin/env bash
# run-upgrade.sh JDK STEP:SHA [STEP:SHA ...]: ByItemUpgrade on ONE database directory, each step on ~/build-scratch/engine-SHA.jar
# (libs from the image, engine jar and shaded HA jar swapped out); JOPTS passes -D flags.
JDK=$1; shift; IMG=${IMG:-arcadedb-snap:cb43e1e062}
cd "$(dirname "$0")"; T=$(mktemp -d ~/build-scratch/run-upgrade-XXXXXX); mkdir -p "$T/base" "$T/disk"; cp ByItemUpgrade.java "$T/"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." "$T/base/" >/dev/null; docker rm -v "$cid" >/dev/null
rm -f "$T"/base/arcadedb-engine-*.jar "$T"/base/arcadedb-ha-raft-*-shaded.jar
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 0-3 -m 8g -e HOME=/w -v $T:/w -w /w eclipse-temurin:$JDK-jdk"
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
for s in "$@"; do
  step=${s%%:*}; sha=${s##*:}
  if [ ! -d "$T/lib-$sha" ]; then
    cp -r "$T/base" "$T/lib-$sha"; cp ~/build-scratch/engine-$sha.jar "$T/lib-$sha/"; mkdir -p "$T/cls-$sha"
    $RUN javac -nowarn -cp "/w/lib-$sha/*" -d "/w/cls-$sha" ByItemUpgrade.java 2>&1 | grep -v '^Note' || true
  fi
  $RUN java -Xmx6g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/w/lib-$sha/*:/w/cls-$sha" \
    ByItemUpgrade /w/disk/db "$step" 2>&1 | grep -E 'RESULT|Exception|Error' | sed 's/.*RESULT/RESULT/' | head -400
done
rm -rf "$T"
