#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. run-min.sh Prog.java -> out-min/<Prog>-<sha10>-<jdk>.txt for the four builds (main 03635fd1fb, 26.10.2 e5040d0339) x (JDK 25, 21), embedded, cores 4-7.
set -u; D=$(cd "$(dirname "$0")" && pwd); P=${1%.java}; mkdir -p "$D/out-min"
for S in 03635fd1fb e5040d0339; do for J in 25 21; do
  mkdir -p "$D/work-min"; docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 4-7 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" -v "$D/work-min:/r" \
    eclipse-temurin:$J-jdk nice -n 10 java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*" /work/$P.java /r 2>&1 | grep -aE 'RESULT|Exception in|^[[:space:]]+at com.arcadedb' | sed 's/^.*RESULT /RESULT /' > "$D/out-min/$P-$S-$J.txt"; rm -rf "$D/work-min"
done; done; cat "$D/out-min/$P-03635fd1fb-25.txt"; for f in "$D"/out-min/$P-*.txt; do echo "$f $(sed 1d "$f" | md5sum | cut -c1-8)"; done
