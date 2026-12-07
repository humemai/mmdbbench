#!/usr/bin/env bash
# run.sh LIBDIR JDK NAME ROUNDS WARM BATCH ARMS: one CommitBreak JVM in a container on P cores 0-3 (-m 4g, -Xmx2g), txWalFlush=0
# default. Output appended to out/NAME.txt with the conditions before and after (pkg temp, throttle counts, load, MemAvailable).
set -euo pipefail
H=$(dirname "$(readlink -f "$0")"); W=~/hunt-work/commit-20261008
LD=$1; JDK=$2; NAME=$3; ROUNDS=$4; WARM=$5; BATCH=$6; ARMS=$7; JFR=${8:-}
OUT="$H/out/$NAME.txt"; mkdir -p "$H/out" "$H/jfr" "$W/db" "$W/cls-$NAME"
ma=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $((ma - 4096)) -ge 8192 ] || { echo "GIVEUP memory ${ma}" | tee -a "$OUT"; exit 3; }
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 2g --memory-swap 2g -e HOME=/w -v "$H/src":/src:ro \
  -v "$LD":/alib:ro -v "$W/cls-$NAME":/cls eclipse-temurin:21-jdk javac -nowarn -cp '/alib/*' -d /cls /src/Prof.java /src/CommitBreak.java 2>&1 | grep -v '^Note' || true
cond() {
  local tz; tz=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && cat $z/temp; done; true)
  echo "COND $1 $(date -u +%H:%M:%SZ) profile=$(powerprofilesctl get) load=$(cut -d' ' -f1-3 /proc/loadavg) pkgC=$((tz/1000)) core_thr0-3=$(for c in 0 1 2 3; do cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count; done | tr '\n' ,) memavail_mb=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"
}
JOPT="-Xms2g -Xmx2g -Darcadedb.txWalFlush=0 --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
[ "$JDK" = 25 ] && JOPT="$JOPT -XX:+UseCompactObjectHeaders"
{ echo "== $(date -u +%FT%TZ) $NAME lib=$LD engine=$(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk=$JDK rounds=$ROUNDS warm=$WARM batch=$BATCH arms=$ARMS"; cond before; } | tee -a "$OUT"
rm -rf "$W/db/$NAME"
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -w /db \
  -v "$LD":/alib:ro -v "$W/cls-$NAME":/cls:ro -v "$W/db":/db -v "$H/jfr":/jfr eclipse-temurin:$JDK-jdk \
  java $JOPT -cp '/alib/*:/cls' CommitBreak /db/$NAME $ROUNDS $WARM $BATCH $ARMS $JFR 2>&1 | grep -E '^(CONF|CALIB|RESULT|arm|ENV|ROUNDS|JFR|SUM|TOOL)|Exception|Error' | tee -a "$OUT"
cond after | tee -a "$OUT"
rm -rf "$W/db/$NAME"
