#!/usr/bin/env bash
# fetch.sh [--force]: laptop. Pulls the results from mini (read-only there) and scores them (results/score.txt, score.json). Refuses until mini wrote DONE unless --force.
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=ab-2610/out/pq-speed-20261022
if [ "${1:-}" != "--force" ] && ! ssh mini "test -s ~/$R/DONE"; then echo "not finished: $(ssh mini 'tail -n 3 ~/STATUS.txt | cut -c1-160')"; exit 1; fi
mkdir -p $BUILD_SCRATCH/pq-speed-prep-src/results; rsync -a --exclude 'captune/*.cap*.txt' "mini:$R/" $BUILD_SCRATCH/pq-speed-prep-src/results/
python3 -I "$D/score.py" $BUILD_SCRATCH/pq-speed-prep-src/results --ab $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py --noise $BUILD_SCRATCH/pq-speed-prep-src/results/noise-slice.jsonl
