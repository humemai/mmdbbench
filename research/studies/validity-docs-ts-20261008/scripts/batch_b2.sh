#!/usr/bin/env bash
# second batch: index maintenance and parameter types, the real dbgen data, the served load paths, the document arm of the TS lane, DECIMAL, weird tags, served TS line protocol
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_ts.sh')" -gt 0 ]; do sleep 5; done
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | cut -c1-900; }
run idx_scn.py 3000 seq 1 main,off 25
run idx_scn.py 3000 sparse 2 main,off 25
run idx_scn.py 3000 neg 3 main,off 25
run docs_scn.py 600572 real 1 main,off 25 7 12
run docs_content.py 50000 1 tpch main,off 25 http
run docs_content.py 50000 2 nulls main,off 25 http
run docs_content.py 50000 3 edge main,off 25 emb
run ts_doc.py regular 100 1080 1 main,off 25
run ts_doc.py skew 300 360 2 main,off 25
run dec_scn.py 200000 1 main,off 25
run ts_scn.py tags 40 360 11 main,off 25
run ts_scn.py lp regular 100 1080 12 main,off 25 s
run ts_scn.py lp regular 100 1080 13 main,off 25 ms
