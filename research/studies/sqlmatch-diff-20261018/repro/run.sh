#!/usr/bin/env bash
# repro/run.sh CandN.java [args] : runs on main and release 26.10.1, docker cores 12-15, 2g
set -eu
F=$(cd "$(dirname "$0")" && pwd)
for LIB in $HOME/build-scratch/jars-6919aa3cec/arcadedb-lib $HOME/build-scratch/jars-26101/arcadedb-lib; do
  awk '/MemAvailable/ {if ($2 < 12*1048576) {print "LOW MEM"; exit 1}}' /proc/meminfo
  docker run --rm --name smd-repro-$$ --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -e HOME=/work -v "$LIB:/alib:ro" -v "$F:/work" eclipse-temurin:25-jdk java -Xmx1g -XX:+UseCompactObjectHeaders -cp "/alib/*" /work/$1 "${@:2}" 2>&1 | grep -E "rows=|expected|Exception" | grep -v "lck"
done
