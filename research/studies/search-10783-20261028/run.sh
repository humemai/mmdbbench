#!/usr/bin/env bash
# run.sh JARS_DIR [N] [DIM] [NQ] [DATA_DIR]: Search10783 on JDK 25 (docker, cores 4,5, 4 GB, -Xmx3g). Untimed. DATA_DIR (base.npy, q.npy, meta.json) replaces the
# random vectors with real ones (then N and DIM come from the data). Log: run-<jars dir>[-data].log
set -u
J=$1; N=${2:-100000}; DIM=${3:-128}; NQ=${4:-200}; DATA=${5:-}; H=$(cd "$(dirname "$0")" && pwd); tag=$(basename "$(dirname "$J")")${DATA:+-$(basename "$DATA")}
MNT=(); ARG=""; if [ -n "$DATA" ]; then MNT=(-v "$DATA:/data:ro"); ARG=/data; fi
docker run --rm --cpuset-cpus 4,5 -m 4g -v "$J:/jars:ro" "${MNT[@]}" -v "$H:/w" -w /w eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c Search10783.java && java -Xmx3g -cp '/jars/*:/tmp/c' Search10783 /tmp/dbs $N $DIM $NQ $ARG" > "$H/run-$tag.log" 2>&1; rc=$?
tr '\r' '\n' < "$H/run-$tag.log" | grep -oE '(INFO (built|skip)|RESULT) .*' | cut -c1-300; exit $rc
