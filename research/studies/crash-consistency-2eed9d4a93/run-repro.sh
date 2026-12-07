#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# run-repro.sh FILE.java JDK(25|21) TAG [args...]: runs one standalone reproduction (java FILE.java source-launcher mode) in a container on cores 10-11; the first arg to the program is the data dir /d. Output out/TAG.txt.
S=$(cd "$(dirname "$0")" && pwd); F=$(readlink -f "$1"); J=$2; TAG=$3; shift 3; L=${LIB:-$HOME/build-scratch/jars-8bebc13f6b/arcadedb-lib}
D=$HOME/build-scratch/crash-consistency/$TAG; rm -rf "$D"; mkdir -p "$D" "$S/out"; EXTRA=""; [ "$J" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
nice -n 10 taskset -c 10-11 docker run --rm --cpuset-cpus 10-11 -m 5g --memory-swap 5g --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$D:/d" -v "$L:/alib:ro" -v "$(dirname "$F"):/src:ro" -w /d eclipse-temurin:$J-jdk nice -n 10 java -Xmx3g $EXTRA ${XJ:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*' /src/$(basename "$F") /d "$@" 2>&1 | grep -E "RESULT|^engine|Exception" | sed "s/.*RESULT/RESULT/" > "$S/out/$TAG.txt"
rm -rf "$D"; cat "$S/out/$TAG.txt" | cut -c1-500
