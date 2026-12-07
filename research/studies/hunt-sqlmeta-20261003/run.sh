#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(cecb|oct|2691|path) JDK(25|21) [args...]
# Adapted from ../hunt-schema-20261003/run.sh: compiles one Java file against LIB (no ha-raft jar), runs its class in a
# container (cpus 4-7, 8g, -Xmx4g). First arg to main is the db path /w/disk/db, the rest are passed through.
# Databases live on real disk under ~/build-scratch/hunt-sqlmeta. WORK=/some/dir keeps the run dir (for harness runs).
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $L in
  cecb) LD=~/build-scratch/hunt-schema/lib-cecb ;;
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  2691) LD=~/build-scratch/hunt-schema/lib-2691 ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
T=$(mktemp -d ~/build-scratch/hunt-sqlmeta/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
[ -n "$EXTRA_FILES" ] && cp $EXTRA_FILES "$T/"
NAME=huntsqlmeta-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-4-7} -m 8g -e HOME=/w -e TZ=UTC -v $T:/w -v $HOME/build-scratch/hunt-sqlmeta/persist:/p -v $LD:/alib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xmx4g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
[ -n "$KEEP" ] && cp -r "$T/out.log" "$KEEP"
rm -rf "$T"
