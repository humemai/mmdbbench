#!/usr/bin/env bash
# run.sh JARS_DIR TAG [control]: Verify10713 (ArcadeData/arcadedb#10713, fused PQ codes read by the PQ walk) in docker eclipse-temurin 21 and 25 (cores 4,5, -m 4g, -Xmx3g, compact headers
# on 25), SIFT 100k from the vector-quant-screen prep (mounted read-only). Output: out/TAG.txt (header, then INFO/CHECK/RESULT per JDK), raw out/TAG-jdkNN.log.
# Exit 1 on any FAIL, except with `control` (the parent of the fix has no fusedPQWalks counter and is read for what exists; exit 0). Run from the MEASURE lane (MEASURE 1). Untimed.
set -u
J=$1; T=$2; C=${3:-}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; rc=0
D=$BUILD_SCRATCH/vector-quant-screen/data/sift128-100000
{ echo "=== #10713 tag $T $(date -u +%FT%TZ)"
  echo "engine library $J: $(grep -m1 '^commit' "$J/../BUILD-INFO.txt" 2>/dev/null)"
  sha256sum "$J"/arcadedb-engine-*.jar
  for v in 21 25; do
    X=""; [ "$v" = 25 ] && X="-XX:+UseCompactObjectHeaders"
    echo "--- JDK $v"
    docker run --rm --cpuset-cpus 4,5 -m 4g -v "$J:/jars:ro" -v "$D:/data:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:$v-jdk bash -c \
      "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify10713.java && java -Xmx3g $X -cp '/jars/*:/tmp/c' Verify10713 /tmp/db /data/base.npy /data/q.npy $C" > "$O/$T-jdk$v.log" 2>&1 || { rc=1; echo "jdk$v rc=1"; }
    tr '\r' '\n' < "$O/$T-jdk$v.log" | grep -aE '^(INFO|CHECK|RESULT)'
    grep -aqE '^RESULT fails=' "$O/$T-jdk$v.log" || { rc=1; echo "jdk$v: no RESULT fails line (empty run or compile error)"; tail -n 15 "$O/$T-jdk$v.log"; }
  done
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$O/$T.txt" 2>&1
[ "$C" = control ] && exit 0
[ "$rc" -eq 0 ] && ! grep -aq '^CHECK FAIL' "$O/$T.txt"
