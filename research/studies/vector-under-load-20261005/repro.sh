#!/usr/bin/env bash
# repro.sh JAVA_FILE LIB(main|oct) JDK(25|21) [args after dbPath...]
# Compiles and runs one engine-API repro in eclipse-temurin:<JDK>-jdk on cores 6-7 (-m 4g --memory-swap 4g, -Xmx3g), holding the
# cores-6-7 flock shared with graphbatch-caller-tx-20261005 and chain.sh, after the memory gate (../vector-under-load-20261005/gate.sh, outside any
# timeout). JDK 25 runs with -XX:+UseCompactObjectHeaders. JFR=<name> records a profile-settings JFR to out/repro/<name>.jfr. Database under ~/hunt-work/vector-under-load-20261005/repro (removed after).
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
HUNT=$(dirname "$(readlink -f "$0")")
case $L in
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  main) LD=~/build-scratch/lib-1addb51950 ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
LOCK=~/hunt-work/vector-under-load-20261005/cores67.lock
exec 9>$LOCK; flock 9
"$HUNT/gate.sh" 4 >&2
mkdir -p ~/hunt-work/vector-under-load-20261005/repro
T=$(mktemp -d ~/hunt-work/vector-under-load-20261005/repro/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 6-7 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
GAP0=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
echo "# $(date -u +%FT%TZ) lib=$L ($(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber | sed 's/ //g')) jdk=$JDK cpus=6-7 mem=4g"
$RUN $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
JOPTS=""; [ -n "$JFR" ] && JOPTS="-XX:FlightRecorderOptions:stackdepth=96 -XX:StartFlightRecording:filename=/w/rec.jfr,settings=profile,jdk.ThreadPark#threshold=1ms,jdk.JavaMonitorEnter#threshold=1ms"
$RUN $IMG java -Xmx3g $EXTRA $JOPTS --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log"
echo "# rc=$? boottime_minus_monotonic $GAP0 -> $(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')"
cat "$T/out.log"
grep -E "Exception|SEVERE|SEVER|WARNI" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator|A terminally)" | head -${ERRLINES:-12} | sed 's/^/  [stderr] /'
[ -n "$JFR" ] && cp "$T/rec.jfr" "$HUNT/out/repro/$JFR.jfr"
rm -rf "$T"
