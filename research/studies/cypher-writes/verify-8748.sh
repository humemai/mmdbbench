#!/usr/bin/env bash
# The #8735 repro on the filed build (2fa02b3dde) and the fix's merge (e02e86f938, PR #8748), both JDKs, builds interleaved.
cd "$(dirname "$0")"
M="api api-grow cypher-unwind cypher-create-set cypher-merge cypher-merge-oncreate cypher-merge-props"
for j in 25 21; do
  for b in 2fa02b3dde e02e86f938; do
    MODES="$M" ./run.sh arcadedb-snap:$b $j > verify-$b-jdk$j.txt 2>&1
  done
done
echo done
