#!/usr/bin/env bash
# REMOVE WHEN: #10194 and #10269 are verified on PR #10347's merge commit e99aadbaef and commented.
# HashMin (3 index types), TxVisibility NOTUNIQUE_HASH seeds 1-20, SqlWriteCandidates; merge jars vs the 26.10.2 tag, JDK 25 and 21, cores 8-9 (correctness only; the laptop sweep times on 6-7).
cd "$(dirname "$0")"; R=$PWD/..; mkdir -p out
for S in e99aadbaef e5040d0339; do for J in 25 21; do X=""; [ $J = 25 ] && X="-XX:+UseCompactObjectHeaders"
  D=$HOME/build-scratch/pv10347-$S-$J; rm -rf "${D:?}"; mkdir -p $D
  run() { # name, java source dir, source file, args...
    local n=$1 dir=$2 f=$3; shift 3
    timeout 1500 docker run --rm --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $R/$dir:/src:ro -v $D:/db eclipse-temurin:$J-jdk \
      java -Xmx2g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$f "$@" > out/$n-$S-$J.txt 2>&1
    rm -rf "${D:?}"/*; echo "$n $S jdk$J $(wc -l < out/$n-$S-$J.txt) lines"; }
  for T in NOTUNIQUE_HASH NOTUNIQUE UNIQUE_HASH; do run hashmin-$T concurrency-index-20261018 HashMin.java /db/d $T; done
  run txvis-NOTUNIQUE_HASH concurrency-index-20261018 TxVisibility.java /db/d NOTUNIQUE_HASH 1 20
  run sqlw sql-writes-20261017 SqlWriteCandidates.java /db/d
done; done
echo PV10347B-DONE
