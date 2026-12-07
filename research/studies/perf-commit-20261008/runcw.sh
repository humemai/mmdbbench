#!/usr/bin/env bash
# runcw.sh LIBDIR JDK NAME: one CompressWalk JVM in a container on P cores 0-3 (-m 4g, -Xmx2g), txWalFlush=0.
H=$(dirname "$(readlink -f "$0")"); W=~/hunt-work/commit-20261008
LD=$1; JDK=$2; NAME=$3; OUT="$H/out/$NAME.txt"; mkdir -p "$W/db" "$W/cls-cw"
[ "$H/src/CompressWalk.java" -nt "$W/cls-cw/CompressWalk.class" ] && docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 2g --memory-swap 2g -e HOME=/w \
  -v "$H/src":/src:ro -v "$LD":/alib:ro -v "$W/cls-cw":/cls eclipse-temurin:21-jdk javac -nowarn -cp '/alib/*' -d /cls /src/CompressWalk.java 2>&1 | grep -v '^Note'
JOPT="-Xms2g -Xmx2g -Darcadedb.txWalFlush=0 --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
[ "$JDK" = 25 ] && JOPT="$JOPT -XX:+UseCompactObjectHeaders"
rm -rf "$W/db/$NAME"
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -w /db \
  -v "$LD":/alib:ro -v "$W/cls-cw":/cls:ro -v "$W/db":/db eclipse-temurin:$JDK-jdk \
  java $JOPT -cp '/alib/*:/cls' CompressWalk /db/$NAME 9 3 1000 2000 2>&1 | grep -E '^(CONF|RESULT)|Exception|Error' | tee "$OUT"
echo "ENV pkgC=$(( $(cat /sys/class/thermal/thermal_zone*/temp | sort -n | tail -1) / 1000 )) core_thr0-3=$(for c in 0 1 2 3; do cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count; done | tr '\n' ,)" | tee -a "$OUT"
rm -rf "$W/db/$NAME"
