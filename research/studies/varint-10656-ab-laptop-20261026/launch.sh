#!/usr/bin/env bash
# launch.sh = ../regression-sweep-66e6cadca0-20261021/run1.sh (sha256 edcef608f3c3c425) with ONE change: the wait on ~/build-scratch/.laptop-quiet is skipped when NIGHT_DRY=1 (dry runs run inside quiet_build, which holds that flag). Timed runs behave exactly as run1.sh.
# run1.sh JAVA_FILE LIBDIR JDK(25|21) OUT_BASE [program args...]
# 2026-10-11 (sweep 66e6cadca0): CORES (default 14-15, correctness; the A/B driver sets 6-7) and NICE (default 19, 0 for timing) are env, waits while ~/build-scratch/.laptop-quiet exists. Otherwise as below.
# Regression sweep d36b4ca3ae 2026-10-06 (copied from the 354396071e sweep; changes: cores 6-7, own tmp dir, container names sweep-*). Same javac/java invocation as the verify-*/run1.sh scripts of 2026-10-03..05 (compile the
# source unchanged against LIBDIR [+ CLIB], run `java -Xmx$XMX [-XX:+UseCompactObjectHeaders on 25] $JVMFLAGS
# --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp ... Class /w/disk/db args...`), changed only
# where the sweep's rules say: cores 4-5, container -m $MEM --memory-swap $MEM (default 2g), memory gate
# MemAvailable - MEM >= 8 GiB before each container (60 s re-check, 2 h deadline).
# Env: CLIB (client jar dir, mounted /clib), JVMFLAGS (extra JVM flags), XMX (default 2g), MEM (default 2g),
#      HDIR (dir mounted read-only at /h), ODIR (dir mounted read-write at /o), TZUTC=1 (-e TZ=UTC, as verify-9158 had), TZNAME=<zone> (-e TZ=<zone>),
#      NODB=1 (do not prepend /w/disk/db), TMO (seconds, default 900), DATADIR (dir mounted read-only at /data);
#      an argument "@DB@" is replaced by /w/disk/db and then nothing is prepended (as verify-9219-9223/run1.sh).
# Writes OUT_BASE.raw (javac + stdout + stderr), OUT_BASE.txt (stdout), OUT_BASE.stderr (exception/log lines of stderr).
set -u
F=$(readlink -f "$1"); LD=$(readlink -f "$2"); JDK=$3; OB=$4; shift 4
C=$(basename "$F" .java)
CORES=${CORES:-14-15}; NICE=${NICE:-19}; XMX=${XMX:-2g}; MEM=${MEM:-2g}; JVMFLAGS=${JVMFLAGS:-}; TMO=${TMO:-900}
NICEP=""; [ "$NICE" != 0 ] && NICEP="nice -n $NICE"
Q=$HOME/build-scratch/.laptop-quiet
while [ -z "${NIGHT_DRY:-}" ] && [ -e "$Q" ]; do echo "run1: $Q present, waiting" >&2; sleep 60; done   # NIGHT_DRY=1: a dry run is itself started under quiet_build, which holds this flag
ls "$LD" | grep -qi 'ha-raft' && { echo "refusing: ha-raft jar in $LD"; exit 2; }
CLIB=${CLIB:-}; CMNT=(); CCP=""; [ -n "$CLIB" ] && { CMNT=(-v "$(readlink -f "$CLIB"):/clib:ro"); CCP=":/clib/*"; }
HM=(); [ -n "${HDIR:-}" ] && HM+=(-v "$(readlink -f "$HDIR"):/h:ro")
[ -n "${DATADIR:-}" ] && HM+=(-v "$(readlink -f "$DATADIR"):/data:ro")
[ -n "${ODIR:-}" ] && { mkdir -p "$ODIR"; HM+=(-v "$(readlink -f "$ODIR"):/o"); }
TZE=(); [ "${TZUTC:-0}" = 1 ] && TZE=(-e TZ=UTC); [ -n "${TZNAME:-}" ] && TZE=(-e "TZ=$TZNAME")
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
case "$MEM" in *m) MEMMB=${MEM%m};; *) MEMMB=$(( ${MEM%g} * 1024 ));; esac   # 2026-10-11: caps in MiB are allowed (MEM=1536m)
wait_mem() {
  local deadline=$(( $(date +%s) + ${GATE_WAIT:-60} )) a
  while :; do
    a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
    [ $(( a - MEMMB )) -ge 8192 ] && return 0
    [ "$(date +%s)" -ge "$deadline" ] && { echo "run1: MemAvailable ${a} MB, memory wait deadline passed" >&2; return 1; }
    echo "run1: MemAvailable ${a} MB, waiting a minute" >&2; sleep 60
  done
}
mkdir -p "$HOME/hunt-work/sweep-af98/tmp" "$(dirname "$OB")"
T=$(mktemp -d "$HOME/hunt-work/sweep-af98/tmp/run-XXXXXX"); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=sweep-af98-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CORES" -m "$MEM" --memory-swap "$MEM" -e HOME=/w "${TZE[@]}" -v "$T:/w" -v "$LD:/alib:ro" "${CMNT[@]}" "${HM[@]}" -w /w)
IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
DBARG=(/w/disk/db); [ "${NODB:-0}" = 1 ] && DBARG=()
PA=(); for x in "$@"; do if [ "$x" = "@DB@" ]; then PA+=(/w/disk/db); DBARG=(); else PA+=("$x"); fi; done
set -- "${PA[@]}"
HDR="# engine jar stamp: $STAMP| lib: $(basename "$LD") | image: $IMG ($(docker image inspect $IMG --format '{{.Id}}' | cut -c8-19)) | flags: -Xmx$XMX $EXTRA $JVMFLAGS | mem: $MEM cpuset $CORES nice $NICE | args: ${DBARG[*]} $* | clib: ${CLIB:-none} | source: $(basename "$F") sha256 $(sha256sum "$F" | cut -c1-16)"
wait_mem || { echo "# SKIPPED: memory gate (MemAvailable minus cap under 8 GiB for 10 min, re-run later)" > "$OB.txt"; rm -rf "$T"; exit 125; }
"${RUN[@]}" --name "$NAME-c" "$IMG" javac -nowarn -cp "/alib/*$CCP" -d /w/cls "$C.java" > "$T/javac.log" 2>&1
wait_mem || { echo "# SKIPPED: memory gate (MemAvailable minus cap under 8 GiB for 10 min, re-run later)" > "$OB.txt"; rm -rf "$T"; exit 125; }
# shellcheck disable=SC2086
timeout "$TMO" "${RUN[@]}" --name "$NAME" "$IMG" $NICEP java -Xmx$XMX $EXTRA $JVMFLAGS --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*$CCP:/w/cls" "$C" "${DBARG[@]}" "$@" > "$T/out.log" 2> "$T/err.log"
RC=$?
[ $RC = 124 ] && docker kill "$NAME" >/dev/null 2>&1
{ echo "$HDR"; echo "# exit $RC"; cat "$T/out.log"; } > "$OB.txt"
{ echo "$HDR"; echo "# exit $RC"; echo "## javac"; cat "$T/javac.log"; echo "## stdout"; cat "$T/out.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
{ echo "$HDR"; grep -E "Exception|Error|SEVER|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)|terminally deprecated|polyglot engine uses a fallback" || true; } > "$OB.stderr"
rm -rf "$T"
exit $RC
