#!/usr/bin/env bash
# run1.sh JAVA_FILE LIBDIR JDK(25|21) OUT_BASE [args after the db dir...]
# Correctness check, not timing. Compiles JAVA_FILE unchanged and runs it against LIBDIR on eclipse-temurin:JDK-jdk,
# cores 12-15, -m 3g --memory-swap 3g, -Xmx2g (laptop rule; the filed #9032 command says -Xmx4g, heap use here is tiny).
# JDK 25 adds -XX:+UseCompactObjectHeaders. JVMFLAGS (env) adds flags before the class name, e.g. -Duser.timezone=Asia/Seoul.
# Writes OUT_BASE.raw (javac + stdout + stderr), OUT_BASE.txt (stdout), OUT_BASE.stderr (exception/log lines of stderr).
# Each file starts with the engine jar's own buildNumber, the source sha256, the lib dir, and the image id.
# CLIB (env) mounts a client-driver jar dir at /clib and adds it to the classpath (the Neo4j Java driver 6.3.0 set of the protocol hunt).
# Before each container: MemAvailable minus 3 GB must be at least 8 GB, re-checked every minute, 2 h deadline.
set -u
F=$(readlink -f "$1"); LD=$(readlink -f "$2"); JDK=$3; OB=$4; shift 4
C=$(basename "$F" .java)
V=$(cd "$(dirname "$0")" && pwd)
JVMFLAGS=${JVMFLAGS:-}
CLIB=${CLIB:-}; CMNT=""; CCP=""; [ -n "$CLIB" ] && { CMNT="-v $(readlink -f "$CLIB"):/clib:ro"; CCP=":/clib/*"; }
wait_mem() {
  local deadline=$(( $(date +%s) + 7200 )) a
  while :; do
    a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
    [ $(( a - 3072 )) -ge 8192 ] && return 0
    [ "$(date +%s)" -ge "$deadline" ] && { echo "run1: MemAvailable ${a} MB, memory wait deadline passed" >&2; return 1; }
    echo "run1: MemAvailable ${a} MB, waiting a minute" >&2; sleep 60
  done
}
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
mkdir -p "$HOME/hunt-work/verify-9163/tmp"
T=$(mktemp -d "$HOME/hunt-work/verify-9163/tmp/run-XXXXXX"); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=v9155-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 3g --memory-swap 3g -e HOME=/w -v $T:/w -v $LD:/alib:ro $CMNT -w /w"
IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
HDR="# engine jar stamp: $STAMP| lib: $LD | image: $IMG ($(docker image inspect $IMG --format '{{.Id}}' | cut -c8-19)) | flags: -Xmx2g $EXTRA $JVMFLAGS | args: $* | clib: ${CLIB:-none} | source: $(basename "$F") sha256 $(sha256sum "$F" | cut -c1-16)"
wait_mem || { rm -rf "$T"; exit 125; }
$RUN --name $NAME-c $IMG javac -nowarn -cp "/alib/*$CCP" -d /w/cls "$C.java" > "$T/javac.log" 2>&1
wait_mem || { rm -rf "$T"; exit 125; }
# shellcheck disable=SC2086
$RUN --name $NAME $IMG java -Xmx2g $EXTRA $JVMFLAGS --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*$CCP:/w/cls" "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log"
RC=$?
{ echo "$HDR"; echo "# exit $RC"; cat "$T/out.log"; } > "$OB.txt"
{ echo "$HDR"; echo "# exit $RC"; echo "## javac"; cat "$T/javac.log"; echo "## stdout"; cat "$T/out.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
{ echo "$HDR"; grep -E "Exception|Error|SEVER|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)|terminally deprecated|polyglot engine uses a fallback" || true; } > "$OB.stderr"
rm -rf "$T"
exit $RC
