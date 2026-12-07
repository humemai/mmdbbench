#!/usr/bin/env bash
# REMOVE WHEN: see ProfileWarn.java. run.sh <sha10> <jdk> -> out-<sha10>-<jdk>.txt: ProfileWarn (low-ram as a JVM flag, without and with loading
# GlobalConfiguration first, and no profile) and ProfileLost (low-ram, low-cpu, high-performance)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; mkdir -p "$D/out"; O=$D/out/out-$S-$J.txt; : > "$O"
R=(docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 12-13 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" eclipse-temurin:$J-jdk java -Xmx2g)
for args in "-Darcadedb.profile=low-ram|" "-Darcadedb.profile=low-ram|touch" "-Dx=1|"; do
  jo=${args%|*}; t=${args#*|}
  "${R[@]}" $jo -cp "/alib/*" /work/ProfileWarn.java /tmp/pw $t 2>&1 | grep -oE "Configuration profile PARTIALLY applied: [0-9]+ database|RESULT.*" | sed "s/^/[$jo $t] /" >> "$O"
done
for P in low-ram low-cpu high-performance; do "${R[@]}" -Darcadedb.profile=$P -cp "/alib/*" /work/ProfileLost.java 2>&1 | grep -o 'RESULT.*' >> "$O"; done
cat "$O"
