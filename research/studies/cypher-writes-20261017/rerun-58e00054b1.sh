#!/usr/bin/env bash
# REMOVE WHEN: the 58e00054b1 differential rerun is read
# copy of rerun.sh: main arm only on jars-58e00054b1 / JDK 25 (LIB, TAG env), outputs out-58e00054b1/; no run_builds.sh, no summary.py (it hardcodes out/)
set -eu
cd "$(dirname "$0")"; mkdir -p out out-58e00054b1
export LIB=$HOME/build-scratch/jars-58e00054b1/arcadedb-lib TAG=58e00054b1
O=out-58e00054b1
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
