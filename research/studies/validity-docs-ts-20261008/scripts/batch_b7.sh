#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b6.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_b5.sh')" -gt 0 ]; do sleep 5; done
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
for t in main off; do L=lib-main-cdb2df25be; [ $t = off ] && L=lib-official; mkdir -p $W/tmpc-$t; $J/jdk21/bin/javac -nowarn -cp "$W/$L/*" -d $W/tmpc-$t .notes/bench/repros/validity-docs-ts-20261006/src/Hunt.java 2>/dev/null; mv $W/tmpc-$t/Hunt.class $W/cls-$t/Hunt.class.new && mv $W/cls-$t/Hunt.class.new $W/cls-$t/Hunt.class; rmdir $W/tmpc-$t; done
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | cut -c1-300; }
run ts_state_scn.py regular 1000 400 71 main,off 25
