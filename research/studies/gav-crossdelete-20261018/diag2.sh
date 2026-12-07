#!/usr/bin/env bash
# REMOVE WHEN: the #10303 view question is answered. diag2.sh SHA10 MODE SEED_FROM SEED_TO: GavViewDiag2 on cores 8-11, 5 GB, JDK 25.
H=$(cd "$(dirname "$0")" && pwd); S=$1; M=$2; A=$3; B=$4
D=$HOME/build-scratch/gav-diag2/$S-$M; rm -rf "${D:?}"; mkdir -p "$D" "$H/out"
timeout 3000 docker run --rm --cpuset-cpus ${ARC_CPUS:-8-11} -m 5g --memory-swap 5g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
  eclipse-temurin:25-jdk java -Xmx3g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/GavViewDiag2.java /db "$M" "$A" "$B" 2>&1 \
  | grep -aoE "(RESULT|DONE|SAMERID|INFO view) .*|^  .*|[A-Za-z.]*Exception: .*|error: .*" > "$H/out/diag2-$S-$M-$A-$B.txt"
rm -rf "${D:?}"; grep -a "DONE" "$H/out/diag2-$S-$M-$A-$B.txt" || tail -5 "$H/out/diag2-$S-$M-$A-$B.txt"
