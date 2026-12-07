#!/usr/bin/env bash
# run1.sh JAVA_FILE LIBDIR JDK(25|21) OUT_BASE [args after the db dir...]
# Correctness check, not timing. Compiles JAVA_FILE unchanged and runs it against LIBDIR on eclipse-temurin:JDK-jdk,
# cores 12-15, -m 3g --memory-swap 3g, -Xmx2g (HUNT-PLAN laptop rule; the filed command says -Xmx8g, heap use here is tiny).
# JDK 25 adds -XX:+UseCompactObjectHeaders. Writes OUT_BASE.raw (stdout+stderr), OUT_BASE.txt (stdout), OUT_BASE.stderr.
# Each file starts with the engine jar's own buildNumber, the source sha256, and the lib dir.
# The hunt dir is mounted read-only at /h (for CyHarness graph/query files), out/ of this dir at /o.
set -u
F=$(readlink -f "$1"); LD=$(readlink -f "$2"); JDK=$3; OB=$4; shift 4
C=$(basename "$F" .java)
V=$(cd "$(dirname "$0")" && pwd)
H=$V/../hunt-cypher-20261003
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
T=$(mktemp -d ~/build-scratch/run-v89-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=v8992-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 3g --memory-swap 3g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $H:/h:ro -v $V/out:/o -w /w"
IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
HDR="# engine jar stamp: $STAMP| lib: $LD | image: $IMG ($(docker image inspect $IMG --format '{{.Id}}' | cut -c8-19)) | flags: -Xmx2g $EXTRA | source: $(basename "$F") sha256 $(sha256sum "$F" | cut -c1-16)"
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" > "$T/javac.log" 2>&1
$RUN --name $NAME $IMG java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log"
RC=$?
{ echo "$HDR"; echo "# exit $RC"; cat "$T/out.log"; } > "$OB.txt"
{ echo "$HDR"; echo "# exit $RC"; echo "## javac"; cat "$T/javac.log"; echo "## stdout"; cat "$T/out.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
{ echo "$HDR"; grep -E "Exception|Error|SEVERE|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)|terminally deprecated|polyglot engine uses a fallback" || true; } > "$OB.stderr"
rm -rf "$T"
exit $RC
