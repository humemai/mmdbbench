#!/usr/bin/env bash
# REMOVE WHEN: PR #10347 is pre-verified (comment posted or dropped) and, after its merge, verified.
# run.sh: SqlWriteCandidates, MvSubquery, HashMin x3, TxVisibility NOTUNIQUE_HASH 1-20 on head fee43e3af6 and main 6d7e4400a3, JDK 25 and 21, cpuset 8-9 only.
cd "$(dirname "$0")"; R=$(cd ..; pwd); O=$PWD/out; mkdir -p $O
H=fee43e3af6; RUN=$1; L=$HOME/build-scratch/jars-$H/arcadedb-lib
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt | tee $O/buildinfo-$H.txt
for S in $H 6d7e4400a3; do for J in 25 21; do
  X="--enable-native-access=ALL-UNNAMED"; [ $J = 25 ] && X="$X -XX:+UseCompactObjectHeaders"
  D=$HOME/build-scratch/pr10347-$S-$J; rm -rf "${D:?}"; mkdir -p $D
  dj() { timeout 1500 docker run --rm --cpuset-cpus 8-9 -m 3g --memory-swap 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $R:/r:ro -v $D:/db eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' "$@" 2>&1; }
  dj /r/sql-writes-20261017/SqlWriteCandidates.java /db/sw | grep -ao "RESULT .*" > $O/sw-$S-$J.txt; echo "sw $S $J $(wc -l < $O/sw-$S-$J.txt)"
  dj /r/mv-subquery-20261018/MvSubquery.java /db/mv | grep -ao "RESULT .*" > $O/mv-$S-$J.txt; echo "mv $S $J $(wc -l < $O/mv-$S-$J.txt)"
  for K in NOTUNIQUE_HASH NOTUNIQUE UNIQUE_HASH; do dj /r/concurrency-index-20261018/HashMin.java /db/hm-$K $K | grep -ao "RESULT .*" > $O/hm-$K-$S-$J.txt; echo "hm $K $S $J $(wc -l < $O/hm-$K-$S-$J.txt)"; done
  dj /r/concurrency-index-20261018/TxVisibility.java /db/tx NOTUNIQUE_HASH 1 20 | grep -aoE "(RESULT|DONE) .*" > $O/tx-$S-$J.txt; echo "tx $S $J $(wc -l < $O/tx-$S-$J.txt)"
  rm -rf "${D:?}"
done; done
echo PR10347-DONE
