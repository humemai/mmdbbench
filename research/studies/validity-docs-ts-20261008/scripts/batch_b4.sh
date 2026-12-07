#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b3.sh')" -gt 0 ]; do sleep 5; done
# refresh the Hunt class (stress op) atomically
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
for t in main off; do L=lib-main-cdb2df25be; [ $t = off ] && L=lib-official; mkdir -p $W/tmpc-$t; $J/jdk21/bin/javac -nowarn -cp "$W/$L/*" -d $W/tmpc-$t .notes/bench/repros/validity-docs-ts-20261006/src/Hunt.java 2>/dev/null; mv $W/tmpc-$t/Hunt.class $W/cls-$t/Hunt.class.new && mv $W/cls-$t/Hunt.class.new $W/cls-$t/Hunt.class; rmdir $W/tmpc-$t; done
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | cut -c1-900; }
run dec_scn.py 200000 1 main,off 25
run ts_scn.py tags 40 360 11 main,off 25
run crash_scn.py docs main,off 25 50000 1 tpch
run stress_scn.py regular 1000 1080 21 150 main,off 25
run stress_scn.py ooo 100 2160 22 150 main 25
