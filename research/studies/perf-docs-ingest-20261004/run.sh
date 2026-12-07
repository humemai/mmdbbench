#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(ce10|oct|path) JDK(25|21) [args...]
# Copied from hunt-schema-20261003/run.sh; changed (later: power profile and memory pressure stamped, --memory-swap = -m): cpuset 4-5, container prefix perfdocs-,
# database root ~/build-scratch/perf-docs, -m 4g / -Xmx2g (XMX overrides), and /out mounted
# (the hunt's out/ dir) so a JFR file written by the program survives the run.
# Compiles one Java file against LIB and runs its class; first arg to main is the db path /w/disk/db.
# Jar sets live in ~/build-scratch/hunt-schema/lib-* (copies without arcadedb-ha-raft-*-shaded.jar).
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
HUNT=$(dirname "$(readlink -f "$0")")
case $L in
  ce10) LD=~/build-scratch/hunt-schema/lib-ce10 ;;
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
mkdir -p ~/build-scratch/perf-docs "$HUNT/out/jfr"
T=$(mktemp -d ~/build-scratch/perf-docs/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=perfdocs-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-4-5} -m ${MEM:-4g} --memory-swap ${MEM:-4g} -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -v $HUNT/out/jfr:/out -w /w ${DOCKER_EXTRA}"; IMG=eclipse-temurin:$JDK-jdk
mp() { echo "memstall_total_us=$(awk '/^some/{sub("total=","",$5); print $5}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat)"; }
P0="start $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get 2>/dev/null) $(mp)"
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xms${XMX:-2g} -Xmx${XMX:-2g} $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
echo "# $P0, end $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get 2>/dev/null) $(mp) lib=$L ($(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber | sed 's/ //g')) jdk=$JDK cpus=${CPUS:-4-5} xmx=${XMX:-2g} jopts=${JOPTS}"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
rm -rf "$T"
