#!/bin/bash
# REMOVE WHEN: the HTTP begin isolationLevel observation is reported upstream and closed (or found to be fine).
set -e
D=$(cd "$(dirname "$0")" && pwd)
rm -rf ~/build-scratch/iso-probe/data; mkdir -p ~/build-scratch/iso-probe/data
docker run --rm --name iso-probe --user $(id -u):$(id -g) -e HOME=/tmp --cpuset-cpus 10-11 -m 3g \
  -v ~/build-scratch/jars-6d7e4400a3/arcadedb-lib:/alib:ro -v $D:/work:ro -v ~/build-scratch/iso-probe:/data -w /data \
  eclipse-temurin:25-jdk java -Xmx2g -cp "/alib/*" /work/Probe.java /data/data > $D/out.txt 2>&1
grep -q '^EMBEDDED' $D/out.txt || { echo "INCOMPLETE"; tail -30 $D/out.txt; exit 1; }
grep -E '^(db default|HTTP|EMBEDDED)' $D/out.txt
