#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
S=.notes/bench/repros/validity-docs-ts-20261006/scripts/docs_oltp.py
run() { uv run --no-config --with duckdb --with numpy python -W ignore -u $S "$@" 2>&1 | cut -c1-700; }
run 1 seq 100 100 1 main,off 25
run 2 sparse 50 50 2 main,off 25
run 50000 neg 1000 1000 3 main,off 25
run 50000 clustered 1000 1000 4 main,off 25
run 200000 seq 2000 2000 5 main,off 25
run 200000 sparse 2000 2000 6 main,off 25
