#!/usr/bin/env bash
# REMOVE WHEN: the b6e4bdb460 differential rerun is read
# copy of rerun.sh: main arm only on jars-b6e4bdb460 / JDK 25 (LIB, TAG env), outputs out-b6e4bdb460/; no run_builds.sh, no summary.py
set -eu
cd "$(dirname "$0")"; mkdir -p out out-b6e4bdb460
export LIB=$HOME/build-scratch/jars-b6e4bdb460/arcadedb-lib TAG=b6e4bdb460
O=out-b6e4bdb460
python3 -I gen_cases.py gen $O/w2.jsonl 4500 20261017
./run_all.sh $O/w2.jsonl $O/w2
python3 -I shrink_w.py sigs $O/w2.jsonl $O/w2 > $O/w2.sigs.txt; python3 -I fam_w.py $O/w2.jsonl $O/w2 > $O/w2.fam.txt
python3 -I gen_cases.py manual final_cases.json $O/final.jsonl
FRESH=1 QTMO=4 ./run_all.sh $O/final.jsonl $O/final
