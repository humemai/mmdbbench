#!/usr/bin/env bash
# REMOVE WHEN: the b6e4bdb460 differential rerun is read
# copy of rerun.sh: main arm only on jars-b6e4bdb460 / JDK 25 (LIB, TAG env), outputs out-b6e4bdb460/; no run_builds.sh, no summary.py (it hardcodes out/)
set -eu
cd "$(dirname "$0")"; mkdir -p out out-b6e4bdb460
export LIB=$HOME/build-scratch/jars-b6e4bdb460/arcadedb-lib TAG=b6e4bdb460
O=out-b6e4bdb460
python3 -I gen_cases.py gen $O/w1.jsonl 3500 20261017
./run_all.sh $O/w1.jsonl $O/w1
python3 -I compare_w.py $O/w1.jsonl $O/w1 -v > $O/w1.counts.txt
for e in arc arcauto neo lad; do cp $O/w1.$e.jsonl $O/w1a.$e.jsonl; done
cp $O/w1.arcauto.jsonl $O/w1a.arc.jsonl
python3 -I compare_w.py $O/w1.jsonl $O/w1a > $O/w1a.counts.txt
for b in min min2; do
  python3 -I gen_cases.py manual ${b}_cases.json $O/$b.jsonl
  QTMO=8 ./run_all.sh $O/$b.jsonl $O/$b
  python3 -I compare_w.py $O/$b.jsonl $O/$b > $O/$b.counts.txt
done
docker rm -f -v cwrite-neo4j
