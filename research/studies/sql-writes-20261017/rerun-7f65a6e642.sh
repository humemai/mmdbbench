#!/usr/bin/env bash
# REMOVE WHEN: the 7f65a6e642 differential rerun is read
# copy of rerun.sh: main arm only on jars-7f65a6e642 / JDK 25 (LIB, TAG env), outputs out-7f65a6e642/; no run_builds.sh, no summary.py
set -eu
cd "$(dirname "$0")"; mkdir -p out out-7f65a6e642
export LIB=$HOME/build-scratch/jars-7f65a6e642/arcadedb-lib TAG=7f65a6e642
O=out-7f65a6e642
python3 -I gen_cases.py gen $O/w2.jsonl 4500 20261017
./run_all.sh $O/w2.jsonl $O/w2
python3 -I shrink_w.py sigs $O/w2.jsonl $O/w2 > $O/w2.sigs.txt; python3 -I fam_w.py $O/w2.jsonl $O/w2 > $O/w2.fam.txt
python3 -I gen_cases.py manual final_cases.json $O/final.jsonl
FRESH=1 QTMO=4 ./run_all.sh $O/final.jsonl $O/final
