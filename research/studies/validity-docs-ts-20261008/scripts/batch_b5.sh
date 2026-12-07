#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b45.sh')" -gt 0 ]; do sleep 5; done
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
for t in main off; do L=lib-main-cdb2df25be; [ $t = off ] && L=lib-official; mkdir -p $W/tmpc-$t; $J/jdk21/bin/javac -nowarn -cp "$W/$L/*" -d $W/tmpc-$t .notes/bench/repros/validity-docs-ts-20261006/src/Hunt.java 2>/dev/null; mv $W/tmpc-$t/Hunt.class $W/cls-$t/Hunt.class.new && mv $W/cls-$t/Hunt.class.new $W/cls-$t/Hunt.class; rmdir $W/tmpc-$t; done
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | cut -c1-900; }
run docs_scn.py 50000 tpch 51 main,off 25
run docs_scn.py 50000 nulls 52 main,off 25
run docs_scn.py 50000 edge 53 main,off 25
run docs_scn.py 50000 skew 54 main,off 25
run ts_scn.py hot 21 360 31 main,off 25
TS_CHUNK=1000 run ts_scn.py regular 100 720 32 main,off 25
TS_CHUNK=65537 run ts_scn.py regular 1000 400 33 main,off 25
TS_CHUNK=1000000 run ts_scn.py regular 1000 400 34 main,off 25
run ts_scn.py regular 100 2160 35 main,off 25 obj
TS_DDL_TAIL="SHARDS 1" run ts_scn.py regular 100 1080 41 main,off 25
TS_DDL_TAIL="SHARDS 8 COMPACTION_INTERVAL 1 HOURS" run ts_scn.py regular 100 1080 42 main,off 25
TS_DDL_TAIL="SHARDS 12" run ts_scn.py skew 100 720 43 main,off 25
run ts_scn.py tags 40 360 44 main,off 25
run docs_scn.py 300000 tpch 5 main,off 25 1 12
run docs_scn.py 300000 skew 6 main,off 25 3 4
run docs_scn.py 300000 tpch 7 main,off 25 11 2
run docs_scn.py 600572 real 8 main,off 25 3 12
run stress_scn.py regular 1000 1080 23 150 main,off 25
run stress_scn.py irregular 300 1080 24 150 main 25
run ts_scn.py hot 21 360 61 main,off 25
run dbl_scn.py 20000 1 main,off 25
