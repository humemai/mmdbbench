#!/usr/bin/env bash
# REMOVE WHEN: see Shrink2.java. shrink2-run.sh SEED KEY CPUS: Shrink2 on seed<SEED>-merge.sql with the merge jars -> shrink2-seed<SEED>.txt
W=$(cd "$(dirname "$0")" && pwd); S=ea180479d7; D=$HOME/build-scratch/shrink2-$1; rm -rf "${D:?}"; mkdir -p "$D"
timeout 3000 docker run --rm --cpuset-cpus "$3" -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $W:/src:ro -v $D:/db eclipse-temurin:25-jdk \
  java -Xmx2g -XX:+UseCompactObjectHeaders -cp '/alib/*' /src/Shrink2.java /db /src/seed$1-merge.sql "$2" 2>&1 | grep -a "^RESULT" > $W/shrink2-seed$1.txt
rm -rf "${D:?}"; echo "seed $1 done"
