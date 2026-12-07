#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(path|3360p) JDK(25|21) [args...]
# Compiles one Java file against the arcadedb lib + tinkergraph jar and runs it in a Temurin container.
# Cores 6-7 ONLY, -m 4g, -Xmx2g. Databases under ~/build-scratch/hunt-gremlin (real disk).
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $L in
  3360p) LD=~/build-scratch/hunt-schema/lib-3360p ;;
  *) LD=$L ;;
esac
ls "$LD" | grep -qi 'ha-raft' && { echo "refusing: ha-raft jar in $LD"; exit 2; }
TG=~/build-scratch/hunt-gremlin/lib-tg
R=~/build-scratch/hunt-gremlin
HD=$(dirname "$F")
T=$(mktemp -d $R/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"; for x in $EXTRAJAVA; do cp "$HD/$x" "$T/"; done
[ -n "$EXTRAFILES" ] && cp $EXTRAFILES "$T/"
NAME=huntgrem-run-$$-$RANDOM
cleanup() { docker kill $NAME $NAME-c >/dev/null 2>&1; rm -rf "$T"; }
trap 'cleanup; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 6-7 -m 4g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $TG:/tg:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*:/tg/*' -d /w/cls "$C.java" $EXTRAJAVA 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout ${TMO:-600} $RUN --name $NAME $IMG java -Xmx2g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/tg/*:/w/cls' "$C" /w/disk "$@" > "$T/out.log" 2> "$T/err.log"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
cleanup
