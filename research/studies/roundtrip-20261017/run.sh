#!/usr/bin/env bash
# run.sh JARS_DIR JDK TAG: RoundTrip on cores 12-15, one container (name rtd-TAG). Output in out/TAG.txt
JARS=$1; JDK=$2; TAG=$3; cd "$(dirname "$0")"; HERE=$(pwd)
T=$(mktemp -d ~/build-scratch/rtd-XXXXXX); mkdir -p "$T/disk"; cp RoundTrip.java Min.java "$T/"
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout 600 docker run --rm --name "rtd-$TAG" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g -e HOME=/w -v "$T:/w" -v "$JARS:/alib:ro" -w /w/disk \
  eclipse-temurin:$JDK-jdk java -Xmx2g $EXTRA -Darcadedb.server.backupDirectory=/w/disk/backups --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*' /w/${PROG:-RoundTrip}.java /w/disk 2>&1 | grep -aE "RESULT|Exception|^[[:space:]]+at com.arcadedb|Caused|WARNI|SEVERE" | sed "s/^.*RESULT /RESULT /" > "$HERE/out/${PROG:-RoundTrip}-$TAG.txt"
rm -rf "$T"
