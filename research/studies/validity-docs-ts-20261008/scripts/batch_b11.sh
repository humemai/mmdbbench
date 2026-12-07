#!/usr/bin/env bash
# the main batteries on the PR #9299 head (22853f4889, main plus the SORTED build and later merges) as a newer-than-cdb2df25be engine
cd $REPOS/humemai/arcadedb-embedded-python
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | grep -v "x.having" | cut -c1-600; }
run docs_scn.py 50000 tpch 201 pr 25 3
run docs_scn.py 50000 nulls 202 pr 25 3
run docs_scn.py 50000 edge 203 pr 25 3
run docs_oltp.py 50000 neg 1000 1000 204 pr 25
run idx_scn.py 3000 sparse 205 pr 25
run churn_scn.py 150 206 pr 25
run ts_scn.py regular 100 2160 207 pr 25
run ts_scn.py edge 20 720 208 pr 25
run ts_scn.py nulls 100 720 209 pr 25
run ts_scn.py ooo 100 720 210 pr 25
run ts_scn.py tags 40 360 211 pr 25
run merge_scn.py 8 4000 50 212 pr 25 1
run crash_scn.py ts pr 25 regular 100 720 213 sealed
run stress_scn.py regular 1000 1080 214 150 pr 25
