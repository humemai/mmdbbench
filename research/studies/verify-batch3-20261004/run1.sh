#!/usr/bin/env bash
# run1.sh JAVA_FILE LIBDIR JDK(25|21) OUT_BASE [args after the db dir...]
# Correctness check, not timing. Compiles JAVA_FILE unchanged against LIBDIR (+ the MongoDB Java driver 5.2.1 jars the
# filed Mongo repros used) and runs it on eclipse-temurin:JDK-jdk, cores 12-15, -m 3g --memory-swap 3g, -Xmx2g
# (laptop rule; the filed Mongo command for #9065 says -Xmx4g, heap use here is tiny). JDK 25 adds -XX:+UseCompactObjectHeaders.
# Before every container: MemAvailable - 3 GB must be >= 8 GB, else wait and re-check every minute.
# The first program argument is the database dir (/w/disk/db), as in the filed commands ("./db", a server root for Mongo).
# Writes OUT_BASE.raw (javac + stdout + stderr), OUT_BASE.txt (stdout), OUT_BASE.stderr (filtered stderr).
# Each file starts with the engine jar's own buildNumber, the source sha256, the lib dir and the image id.
set -u
F=$(readlink -f "$1"); LD=$(readlink -f "$2"); JDK=$3; OB=$4; shift 4
C=$(basename "$F" .java)
CD=$HOME/build-scratch/hunt-plugins/mongo-clib
ls "$LD" | grep -qi 'ha-raft' && { echo "refusing: ha-raft jar in $LD"; exit 2; }
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
memgate() {
  while :; do
    local av; av=$(awk '/^MemAvailable/{print $2}' /proc/meminfo)
    [ $(( av - 3*1024*1024 )) -ge $(( 8*1024*1024 )) ] && return 0
    echo "memgate: MemAvailable ${av} kB, waiting 60 s" >&2; sleep 60
  done
}
T=$(mktemp -d "$HOME/hunt-work/verify-batch3/runs/r-XXXXXX"); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=vb3-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 3g --memory-swap 3g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"
IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
HDR="# engine jar stamp: $STAMP| lib: $(basename "$LD") | image: $IMG ($(docker image inspect $IMG --format '{{.Id}}' | cut -c8-19)) | flags: -Xmx2g $EXTRA | source: $(basename "$F") sha256 $(sha256sum "$F" | cut -c1-16)"
memgate; $RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls "$C.java" > "$T/javac.log" 2>&1
memgate; timeout ${TMO:-600} $RUN --name $NAME $IMG java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/clib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log"
RC=$?
{ echo "$HDR"; echo "# exit $RC"; cat "$T/out.log"; } > "$OB.txt"
{ echo "$HDR"; echo "# exit $RC"; echo "## javac"; cat "$T/javac.log"; echo "## stdout"; cat "$T/out.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
{ echo "$HDR"; grep -E "Exception|Error|SEVERE|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)|terminally deprecated|polyglot engine uses a fallback" || true; } > "$OB.stderr"
rm -rf "$T"
exit $RC
