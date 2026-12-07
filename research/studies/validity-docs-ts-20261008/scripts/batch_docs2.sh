#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
S=.notes/bench/repros/validity-docs-ts-20261006/scripts/docs_scn.py
run() { uv run --no-config --with duckdb --with numpy python -W ignore $S "$@" 2>&1 | grep -v "^  sql"; }
run 300000 tpch 1 main,off 25 11 12
run 300000 skew 2 main,off 25 3 12
run 300000 nulls 3 main 25 1
