#!/usr/bin/env bash
# run.sh CORES NICE JDK OUTFILE PROGRAM -- args...      (one container, one JVM, as scaling-vector-gav-20261011/run1.sh)
# Env: LIB (engine lib dir), PATCH (dir of patched classes, put FIRST on the classpath), DBSRC (a database directory copied to /w/db before the
#      run; the literal arg @DB@ -> /w/db), DATA (default ~/bench-data/bigann, mounted ro at /data), XMX MEM TMO JFR (1 = JFR to OUTFILE.jfr)
#      PRE_COPY_ONLY. Gates as run1.sh: pause while ~/build-scratch/.laptop-quiet exists, MemAvailable - MEM >= 8 GiB.
set -u
CORES=$1; NICE=$2; JDK=$3; OB=$4; PROG=$5; shift 5; [ "${1:-}" = "--" ] && shift
S=$(cd "$(dirname "$0")" && pwd)
LD=${LIB:-$HOME/build-scratch/jars-af98f36528/arcadedb-lib}
XMX=${XMX:-2g}; MEM=${MEM:-3g}; TMO=${TMO:-1800}; DATA=${DATA:-$HOME/build-scratch/perf-hot-20261013/data}
MEMG=$(( ${MEM%[gm]} ))
W=$HOME/build-scratch/perf-hot-20261013; mkdir -p "$W/tmp" "$(dirname "$OB")"
Q=$HOME/build-scratch/.laptop-quiet
while [ -e "$Q" ]; do echo "run: $Q present, waiting" >&2; sleep 60; done
deadline=$(( $(date +%s) + 7200 ))
while :; do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $(( a - MEMG*1024 )) -ge 8192 ] && break
  [ "$(date +%s)" -ge "$deadline" ] && { echo "# SKIPPED: memory gate" > "$OB.txt"; exit 125; }
  echo "run: MemAvailable ${a} MB, waiting" >&2; sleep 60; done
T=$(mktemp -d "$W/tmp/run-XXXXXX"); mkdir -p "$T/cls" "$T/db" "$T/src"; cp "$S"/src/*.java "$T/src/"
[ -n "${DBSRC:-}" ] && cp -r "$DBSRC"/. "$T/db/"
NAME=perfhunt-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
IMG=eclipse-temurin:$JDK-jdk; EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
PA=(); for x in "$@"; do PA+=("${x//@DB@//w/db}"); done
CP="/alib/*:/w/cls"; PM=(); if [ -n "${PATCH:-}" ]; then CP="/patch:$CP"; PM=(-v "$PATCH:/patch:ro"); fi
JF=(); [ "${JFR:-0}" = 1 ] && JF=(-XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints -XX:StartFlightRecording=filename=/w/out.jfr,settings=profile,dumponexit=true${JFROPT:+,$JFROPT} -XX:FlightRecorderOptions=stackdepth=96)
RUN=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CORES" -m "$MEM" --memory-swap "$MEM" -e HOME=/w -v "$T:/w" -v "$LD:/alib:ro" -v "$DATA:/data:ro" "${PM[@]}" -w /w)
thr() { local s=0; for c in ${CORES//,/ }; do case $c in *-*) for i in $(seq ${c%-*} ${c#*-}); do s=$((s+$(cat /sys/devices/system/cpu/cpu$i/thermal_throttle/core_throttle_total_time_ms))); done;; *) s=$((s+$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms)));; esac; done; echo $s; }
PKG=$(( $(cat $(grep -l x86_pkg_temp /sys/class/thermal/thermal_zone*/type | sed s/type/temp/)) / 1000 ))
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(cat "$LD/BUILD-INFO.txt" 2>/dev/null | head -1)
nice -n "$NICE" "${RUN[@]}" --name "$NAME-c" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls /w/src/$PROG.java > "$T/javac.log" 2>&1
TH0=$(thr); T0=$(date +%s.%N)
nice -n "$NICE" timeout "$TMO" "${RUN[@]}" --name "$NAME" "$IMG" java -Xms$XMX -Xmx$XMX $EXTRA "${JF[@]}" ${JVMFLAGS:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "$CP" "$PROG" "${PA[@]}" > "$T/out.log" 2> "$T/err.log"
RC=$?; T1=$(date +%s.%N); TH1=$(thr)
[ $RC = 124 ] && docker kill "$NAME" >/dev/null 2>&1
{ echo "# $STAMP | $IMG $EXTRA ${JVMFLAGS:-} | -Xmx$XMX mem $MEM | cpuset $CORES nice $NICE | patch ${PATCH:-none} | pkg_c $PKG throttle_ms $((TH1-TH0)) t0 $T0 t1 $T1 | exit $RC"; cat "$T/out.log"; } > "$OB.txt"
grep -E "Exception|Error|SEVERE" "$T/err.log" | head -5 >> "$OB.txt"; cat "$T/javac.log" | grep -v '^Note' >> "$OB.txt"
[ -f "$T/out.jfr" ] && mv "$T/out.jfr" "$OB.jfr"
[ "${KEEPDB:-}" = 1 ] && { rm -rf "$W/db-keep-$PROG"; mv "$T/db" "$W/db-keep-$PROG"; }
rm -rf "$T"; exit $RC
