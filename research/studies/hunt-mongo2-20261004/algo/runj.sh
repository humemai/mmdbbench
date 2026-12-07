#!/usr/bin/env bash
# runj.sh File.java JDK: compiles one Java file against the newest engine jars and runs it with a database root as its only argument.
# Cores 8-9 only, -m 4g, -Xmx2g, one container at a time.
F=$(readlink -f "$1"); JDK=$2; C=$(basename "$F" .java)
LD=~/build-scratch/hunt-schema/lib-3360p
R=~/build-scratch/hunt-mongo2
T=$(mktemp -d $R/arun-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntmg2-algoj-$$-$RANDOM
trap 'docker kill $NAME $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-9 -m 4g -e HOME=/w -v $T:/w -v $LD:/alib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout ${TMO:-300} $RUN --name $NAME $IMG java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk > "$T/out.log" 2> "$T/err.log"
cat "$T/out.log"
grep -E "Exception|SEVERE" "$T/err.log" | head -5 | sed 's/^/[stderr] /'
rm -rf "$T"
