#!/usr/bin/env bash
# REMOVE WHEN: the index build mode measurement is filed or dropped. run.sh SHA10 ROWS BUCKETS REPS MODES; one container, cores 4-7, 8 GB.
H=$(cd "$(dirname "$0")" && pwd); S=$1; D=$HOME/build-scratch/ibm-$S; rm -rf "${D:?}"; mkdir -p "$D" "$H/out"
timeout 5400 docker run --rm --cpuset-cpus 4-7 -m 8g --memory-swap 8g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
  eclipse-temurin:25-jdk java -Xmx5g -XX:+UseCompactObjectHeaders -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/${PROG:-IndexBuildModes}.java /db/d "$2" "$3" "$4" "$5" 2>&1 \
  | grep -aoE "(LOAD|RESULT) .*|[A-Za-z.]*Exception: .*|error: .*" > "$H/out/$S-$2-$3.txt"
rm -rf "${D:?}"; cat "$H/out/$S-$2-$3.txt"
