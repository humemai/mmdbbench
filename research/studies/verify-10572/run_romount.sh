#!/usr/bin/env bash
# REMOVE WHEN: the verification comment for ArcadeData/arcadedb#10572 is posted or dropped.
# usage: run_romount.sh SHA10 JDK -> logs/RoMount-SHA10-JDK.txt. A database made on a writable mount, then READ_ONLY open+count+close of the same directory bind-mounted read-only (:ro), then a READ_WRITE open of it (control: must fail, proving the mount is read-only).
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/v10572; D=$(mktemp -d ~/build-scratch/v10572/rom-XXXX); O="$HERE/logs/RoMount-$B-$J.txt"; : > "$O"
run() { # $1 mount flag (rw|ro) $2 mode
  docker run --rm --name v10572-rom-$B-$J-$2-$$ --cpuset-cpus 8-11 -m 2g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v "$D:/d:$1" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
    eclipse-temurin:$J-jdk nice -n 10 java -Xmx512m $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/RoExtra.java $2 /d/db >> "$O" 2>&1; }
run rw create; echo "--- hashes before: $(cd $D/db && md5sum statistics.json last-tx-id.bin | tr '\n' ' ')" >> "$O"; run ro roopen; echo "--- hashes after: $(cd $D/db && md5sum statistics.json last-tx-id.bin | tr '\n' ' ')" >> "$O"; run ro rwopen
rm -rf "$D"; grep -a -c . "$O"
