#!/usr/bin/env bash
set -u
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/vector-filter-topk-20261024
W=$HOME/build-scratch/vecfilter-20261024; mkdir -p $W; cd $W
uv run --no-project --with arcadedb-embedded==26.10.2.post1 python -I $R/probe.py $W/release-db
