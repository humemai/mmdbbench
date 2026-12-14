#!/usr/bin/env bash
# run.sh LIBDIR JDK NAME SIM DIM N SEED : one VectorDiff run in a vfd- container on cores 6-7; output to out/NAME.txt (stdout) and out/NAME.err
# kills only its own container (name vfd-NAME-PID) on INT/TERM. Jars mounted at /alib.
L=$1; JDK=$2; NAME=$3; shift 3
D=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d ~/build-scratch/vfd-XXXXXX); mkdir -p "$T/disk"; cp "$D/VectorDiff.java" "$T/"
CN="vfd-$NAME-$$"; trap 'docker rm -f -v "$CN" >/dev/null 2>&1; rm -rf "$T"' INT TERM
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
docker run --rm --name "$CN" --user "$(id -u):$(id -g)" --cpuset-cpus 6-7 -m 4g -e HOME=/w -v "$T:/w" -v "$L:/alib:ro" -w /w eclipse-temurin:$JDK-jdk \
  java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*' VectorDiff.java /w/disk/db "$@" > "$D/out/$NAME.txt" 2> "$D/out/$NAME.err"
echo "exit $?" >> "$D/out/$NAME.txt"; rm -rf "$T"
