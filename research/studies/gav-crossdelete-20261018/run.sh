#!/usr/bin/env bash
# REMOVE WHEN: the cross-thread edge-delete findings are filed or dropped. run.sh SHA10 JDK MODE SEED_FROM SEED_TO [THREADS] [COMMITS] [VERTICES] [UPDATES]
# One container on cores 8-11, 5 GB; output out/<sha>-<jdk>-<mode>-<from>-<to>.txt.
H=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; M=$3; A=$4; B=$5; T=${6:-2}; C=${7:-200}; NV=${8:-40}; U=${9:-1}; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$HOME/build-scratch/gav-crossdelete/$S-$J-$M; rm -rf "${D:?}"; mkdir -p "$D" "$H/out"
timeout 3000 docker run --rm --cpuset-cpus 8-11 -m 5g --memory-swap 5g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
  eclipse-temurin:$J-jdk java -Xmx3g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/GavCrossDelete.java /db "$M" "$A" "$B" "$T" "$C" "$NV" "$U" 2>&1 \
  | grep -aoE "(RESULT|DONE|INFO view) .*|^  .*|[A-Za-z.]*Exception: .*|^[[:space:]]at .*" > "$H/out/$S-$J-$M-$A-$B-v$NV-u$U.txt"
rm -rf "${D:?}"; grep -a "DONE" "$H/out/$S-$J-$M-$A-$B-v$NV-u$U.txt" || tail -3 "$H/out/$S-$J-$M-$A-$B-v$NV-u$U.txt"
