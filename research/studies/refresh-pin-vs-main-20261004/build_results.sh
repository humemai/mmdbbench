#!/usr/bin/env bash
# RESULTS.md = hand-written head + the tables analyze.py generates from rows.jsonl.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
cd $N && python3 analyze.py > tables.md && cat RESULTS_head.md tables.md > RESULTS.md && wc -l RESULTS.md
