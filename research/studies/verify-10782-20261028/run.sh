#!/usr/bin/env bash
# run.sh JARS_DIR TAG [JDKS] [N] [M] [NQ] [control]: Verify10782 (docker eclipse-temurin, cores 4,5, -m 4g, -Xmx3g, compact headers on 25) on each JDK in JDKS
# (default "21 25"), SIFT from ~/bench-data/dense1m. Defaults N=300000 M=20 NQ=50. Output: out/TAG.txt (header, then INFO/CHECK/RESULT per JDK), raw
# out/TAG-jdkNN.log. Exit 1 on any FAIL, except with `control` (a pre-fix library is expected to FAIL; exit 0). Run from the MEASURE lane (MEASURE 1). Untimed.
set -u
J=$1; T=$2; JDKS=${3:-21 25}; N=${4:-300000}; M=${5:-20}; NQ=${6:-50}; C=${7:-}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; rc=0
D=~/bench-data/dense1m
{ echo "=== #10782 tag $T $(date -u +%FT%TZ) N=$N M=$M NQ=$NQ"
  echo "engine library $J: $(grep -m1 '^commit' "$J/../BUILD-INFO.txt" 2>/dev/null)"
  sha256sum "$J"/arcadedb-engine-*.jar
  for v in $JDKS; do
    X=""; [ "$v" = 25 ] && X="-XX:+UseCompactObjectHeaders"
    echo "--- JDK $v"
    docker run --rm --cpuset-cpus 4,5 -m 4g -v "$J:/jars:ro" -v "$D:/data:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:$v-jdk bash -c \
      "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify10782.java && java -Xmx3g $X -cp '/jars/*:/tmp/c' Verify10782 /tmp/db $N $M $NQ /data/sift_train.npy /data/sift_test.npy" > "$O/$T-jdk$v.log" 2>&1 || { rc=1; echo "jdk$v rc=1"; }
    tr '\r' '\n' < "$O/$T-jdk$v.log" | grep -aE '^(INFO (built|in_cap)|CHECK|RESULT)'
    grep -aqE '^RESULT fails=' "$O/$T-jdk$v.log" || { rc=1; echo "jdk$v: no RESULT fails line (empty run)"; tail -n 15 "$O/$T-jdk$v.log"; }
  done
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$O/$T.txt" 2>&1
[ "$C" = control ] && exit 0
[ "$rc" -eq 0 ]
