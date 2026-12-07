#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
S=.notes/bench/repros/validity-docs-ts-20261006/scripts/ts_scn.py
run() { uv run --no-config --with duckdb --with numpy python -W ignore -u $S "$@" 2>&1 | cut -c1-900; }
run edge 20 720 1 main,off 25
run nulls 100 720 2 main,off 25
run nulls 100 720 3 main,off 25 obj
run dups 100 720 4 main,off 25
run ooo 100 2160 5 main,off 25
run irregular 50 1080 6 main,off 25
run skew 300 360 7 main,off 25
run regular 1000 1080 8 main,off 25
