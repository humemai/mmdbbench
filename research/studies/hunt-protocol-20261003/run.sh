#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(cecb|oct|2691|path) JDK(25|21) [args...]
# Compiles one Java file against LIB + the client drivers and runs it; the server (if any) runs in-process.
# The database root is /w/disk (a real disk under ~/build-scratch/hunt-proto). Cores 4-15.
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
H=$(cd "$(dirname "$0")" && pwd)
case $L in
  cecb) LD=~/build-scratch/hunt-proto/lib-cecb ;;
  oct) LD=~/build-scratch/hunt-proto/lib-oct ;;
  2691) LD=~/build-scratch/hunt-proto/lib-2691 ;;
  *) LD=$L ;;
esac
CD=~/build-scratch/hunt-proto/clientdeps/lib
T=$(mktemp -d ~/build-scratch/hunt-proto/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntproto-run-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-4-15} -m 10g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xmx6g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/clib/*:/w/cls' "$C" /w/disk "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
rm -rf "$T"
