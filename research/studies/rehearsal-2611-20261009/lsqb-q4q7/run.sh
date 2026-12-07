#!/usr/bin/env bash
# usage: run.sh <jar-dir> <jdk-image> <messages> <iters>   (cores 12-15, 4 GiB)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); LIB=$1; IMG=$2; N=${3:-30000}; IT=${4:-20}
docker run --rm -e EXPLAIN --cpuset-cpus ${CPUSET:-12-15} --memory 4g --tmpfs /w:exec,mode=1777,size=2g -v "$LIB":/alib:ro -v "$HERE":/src:ro "$IMG" sh -c "
  mkdir -p /w/cls && javac -nowarn -d /w/cls -cp '/alib/*' /src/LsqbQ4Q7.java 2>&1 | grep -v '^Note:' || true
  java -Xmx3g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' LsqbQ4Q7 /w/db $N $IT 2>&1 | grep -v WARN"
