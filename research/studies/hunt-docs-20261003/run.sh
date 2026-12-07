#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(b22b|cecb|2691|path) JDK(25|21) [args...]
# Compiles one Java file against LIB and runs its class. Args to main are passed after the db path /w/disk/db.
# Extra mounts: set MOUNT="-v host:cont[:ro] ..." (e.g. the statement list). Cores 8-11 only, -m 8g, -Xmx4g.
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $L in
  b22b|cecb|2691|oct) LD=~/build-scratch/hunt-schema/lib-$L ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
mkdir -p ~/build-scratch/hunt-docs
T=$(mktemp -d ~/build-scratch/hunt-docs/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntdocs-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
MNT="$MOUNT"   # full docker -v arguments
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-11 -m 8g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro $MNT -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xmx4g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
rm -rf "$T"
