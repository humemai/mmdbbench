#!/usr/bin/env bash
# usage: run.sh JARS_DIR JDK_IMAGE TAG MODE SEED STEPS  ; one container at a time, cores 12-15
D=$(cd "$(dirname "$0")" && pwd)
J=$1; IMG=$2; TAG=$3; MODE=$4; SEED=$5; STEPS=$6; PROG=${7:-MvFuzz}
CF="-XX:+UseCompactObjectHeaders"; case "$IMG" in *:21-*) CF="";; esac
N="mvd-$TAG-$MODE-$SEED"
docker run --rm -e NOSUB="${NOSUB:-}" -e CF --name "$N" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g \
  -v "$J":/alib:ro -v "$D":/w -w /w "$IMG" \
  java -Xmx2g $CF -cp "/alib/*" "$PROG.java" "$MODE" "$SEED" "$STEPS" 2>&1 | grep -v "^WARNING\|^SLF4J\|^Note:" > "$D/out/$TAG-$MODE-$SEED.txt"
