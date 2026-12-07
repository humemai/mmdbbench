#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(main|oct|2691|path) JDK(25|21) [args...]
# Compiles one Java file and runs its class against the chosen jar set, db at /w/disk/db, cores 4-15.
# The hunt dir is mounted read-only at /h and its out/ dir writable at /o.
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
H=$(cd "$(dirname "$0")" && pwd)
case $L in
  main) LD=~/build-scratch/jars-cecb369df9 ;;
  oct) LD=~/build-scratch/hunt-graph/lib-oct ;;
  2691) LD=~/build-scratch/hunt-graph/lib-2691 ;;
  *) LD=$L ;;
esac
T=$(mktemp -d ~/build-scratch/run-cy-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntcy-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-4-15} -m 10g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $H:/h:ro -v $H/out:/o -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xmx8g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
cat "$T/out.log"
grep -E "Exception|Error|SEVERE|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
rm -rf "$T"
