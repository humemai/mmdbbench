#!/usr/bin/env bash
# run-p.sh JAVA_FILE LIB(cecb|oct|2691) JDK(25|21) [args...]
# Copy of ../hunt-schema-20261003/run.sh for the parser hunt: containers are named huntparser-*, seeds/ is mounted read-only at /seeds,
# out/ read-write at /out, databases live under ~/build-scratch/hunt-parser, -m 8g -Xmx4g, the java exit status is propagated.
# JDK 25 adds -XX:+UseCompactObjectHeaders (as run.sh does); JOPTS adds more java flags.
HERE=$(cd "$(dirname "$0")" && pwd)
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $L in
  cecb|oct|2691) LD=~/build-scratch/hunt-schema/lib-$L ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
mkdir -p ~/build-scratch/hunt-parser "$HERE/out"
T=$(mktemp -d ~/build-scratch/hunt-parser/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntparser-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-8-11} -m 8g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -v $HERE/seeds:/seeds:ro -v $HERE/out:/out -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xmx${XMX:-4g} $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
RC=$?
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
rm -rf "$T"
exit $RC
