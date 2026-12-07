#!/usr/bin/env bash
# One container at a time, low-power cores 12-15, 4 GiB cap, real disk (never /tmp).
# usage: run.sh <lib-dir-name> <jdk-image> <args...>
set -euo pipefail
LIB=$1; IMG=$2; shift 2
HERE=$(cd "$(dirname "$0")" && pwd)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g \
  -v "$HOME/build-scratch/hunt-schema/$LIB:/lib-arcade:ro" \
  -v "$HERE/src:/src:ro" -v "$HERE/data:/data" -v "$HERE/classes-$LIB:/classes" \
  "$IMG" bash -c '
    set -e
    CP=$(ls /lib-arcade/*.jar | tr "\n" ":")
    [ -f /classes/BestPracticeProbe.class ] || javac -d /classes -cp "$CP" /src/BestPracticeProbe.java
    java -Xms2g -Xmx2g -XX:+UseCompactObjectHeaders --add-modules jdk.incubator.vector -cp "/classes:$CP" BestPracticeProbe "$@"
  ' _ "$@"
