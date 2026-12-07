#!/usr/bin/env bash
# REMOVE WHEN: see MinSuper.java. minrun.sh <sha10> <jdk> <tag> [-D... options] -> out/min-<sha10>-<jdk>-<tag>.txt
B=$1; J=$2; T=$3; shift 3; HERE=$(cd "$(dirname "$0")" && pwd); X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-schema "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-schema/min-XXXX); F="$HERE/out/min-$B-$J-$T.txt"
nice -n 10 docker run --rm --cpuset-cpus "${CPUS:-12-13}" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector "$@" -cp '/alib/*' /src/MinSuper.java /d/db 2>&1 | grep -a -o "RESULT.*" > "$F"
rm -rf "$D"; grep "SUMMARY" "$F" || echo "INCOMPLETE $F"
