#!/usr/bin/env bash
# third batch: kill -9 style restarts (docs, OLTP, native time series sealed and mutable)
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b2.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_ts.sh')" -gt 0 ]; do sleep 5; done
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | cut -c1-900; }
run crash_scn.py oltp main,off 25 5000 seq 300 300 1
run crash_scn.py oltp main,off 25 5000 sparse 300 300 2
run crash_scn.py docs main,off 25 50000 tpch
run crash_scn.py ts main,off 25 regular 100 720 1 mutable
run crash_scn.py ts main,off 25 regular 100 720 2 sealed
run crash_scn.py ts main,off 25 ooo 100 720 3 sealed
run dbl_scn.py 20000 1 main,off 25
