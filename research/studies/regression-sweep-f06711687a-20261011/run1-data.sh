#!/usr/bin/env bash
# REMOVE WHEN: the 2026-10-10 fresh-code differential hunt (#9572 views, #9688 time series) is handed back and its findings are filed or dropped.
# run1.sh JAVA_FILE LIBDIR JDK(25|21) OUT_BASE [program args...]
# Like regression-sweep-89100cb279-20261010/run1.sh but: cores 14-15 only (nice 19), one container at a time, -Xmx1536m/-m 2g (coordinator, 2026-10-11: laptop RAM tight),
# stops while ~/build-scratch/.laptop-quiet exists. A persistent data dir (arg DATA, default a fresh temp dir) is mounted at /d (rw);
# the program gets "/d/NAME" style paths from its args; the literal arg @D@ is replaced by /d.
# Env: XMX (1536m) MEM (2g) TMO (900 s) KILLAFTER (seconds: docker kill -s KILL the container after that many seconds, for crash runs) DATA (host dir for /d)
set -u
F=$(readlink -f "$1"); LD=$(readlink -f "$2"); JDK=$3; OB=$4; shift 4
C=$(basename "$F" .java)
XMX=${XMX:-1536m}; MEM=${MEM:-2g}; TMO=${TMO:-900}; JVMFLAGS=${JVMFLAGS:-}
W=$HOME/build-scratch/sweep-f067-w
Q=$HOME/build-scratch/.laptop-quiet
while [ -e "$Q" ]; do echo "run1: $Q present, waiting" >&2; sleep 60; done
MEMG=${MEM%g}
wait_mem() { local deadline=$(( $(date +%s) + 7200 )) a; while :; do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $(( a - MEMG*1024 )) -ge 8192 ] && return 0; [ "$(date +%s)" -ge "$deadline" ] && { echo "run1: memory wait deadline passed" >&2; return 1; }; echo "run1: MemAvailable ${a} MB, waiting a minute" >&2; sleep 60; done; }
wait_mem || { echo "# SKIPPED: memory gate" > "$OB.txt"; exit 125; }
mkdir -p "$W/tmp" "$(dirname "$OB")"
T=$(mktemp -d "$W/tmp/run-XXXXXX"); mkdir -p "$T/cls"; cp "$F" "$T/"
D=${DATA:-$T/d}; mkdir -p "$D"
NAME=sweep-f067-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
PA=(); for x in "$@"; do if [ "$x" = "@D@" ]; then PA+=(/d); else PA+=("$x"); fi; done
RUN=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 14-15 -m "$MEM" --memory-swap "$MEM" -e HOME=/w -v "$T:/w" -v "$D:/d" -v "$LD:/alib:ro" -w /w)
HDR="# engine jar stamp: $STAMP| lib: $(basename "$(dirname "$LD")")/$(basename "$LD") | image: $IMG | flags: -Xmx$XMX $EXTRA $JVMFLAGS | mem: $MEM cpuset 14-15 nice 19 | args: ${PA[*]} | source: $(basename "$F") sha256 $(sha256sum "$F" | cut -c1-16)"
nice -n 19 taskset -c 14-15 "${RUN[@]}" --name "$NAME-c" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls "$C.java" > "$T/javac.log" 2>&1
if [ -n "${KILLAFTER:-}" ]; then ( sleep "$KILLAFTER"; docker kill -s KILL "$NAME" >/dev/null 2>&1 ) & fi
# shellcheck disable=SC2086
nice -n 19 taskset -c 14-15 timeout "$TMO" "${RUN[@]}" --name "$NAME" "$IMG" nice -n 19 java -Xmx$XMX $EXTRA $JVMFLAGS --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" "$C" "${PA[@]}" > "$T/out.log" 2> "$T/err.log"
RC=$?
[ $RC = 124 ] && docker kill "$NAME" >/dev/null 2>&1
{ echo "$HDR"; echo "# exit $RC"; cat "$T/out.log"; } > "$OB.txt"
{ echo "$HDR"; echo "# exit $RC"; echo "## javac"; cat "$T/javac.log"; echo "## stdout"; cat "$T/out.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
{ echo "$HDR"; grep -E "Exception|Error|SEVER|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)|terminally deprecated|polyglot engine uses a fallback" || true; } > "$OB.stderr"
rm -rf "$T"
exit $RC
