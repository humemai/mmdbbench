#!/usr/bin/env bash
# run.sh SPEC.json JDK [SCENARIO]: compiles AlgoRun.java against the newest engine jars and runs every scenario of the spec in embedded mode.
# Cores 8-9 only, -m 4g, -Xmx2g, one container at a time.
S=$(readlink -f "$1"); JDK=$2; ONLY=$3
LD=~/build-scratch/hunt-schema/lib-3360p
R=~/build-scratch/hunt-mongo2
T=$(mktemp -d $R/arun-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$S" "$T/spec.json"; cp "$(dirname "$(readlink -f "$0")")/AlgoRun.java" "$T/"
NAME=huntmg2-algo-$$-$RANDOM
trap 'docker kill $NAME $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-9 -m 4g -e HOME=/w -v $T:/w -v $LD:/alib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls AlgoRun.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout ${TMO:-900} $RUN --name $NAME $IMG java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' AlgoRun /w/disk /w/spec.json $ONLY > "$T/out.log" 2> "$T/err.log"
cat "$T/out.log"
grep -E "Exception|SEVERE" "$T/err.log" | head -5 | sed 's/^/[stderr] /' >&2
rm -rf "$T"
