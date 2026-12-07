#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
# The first batch's JDK 21 runs failed (driver classes compiled by javac 25, class version 69, loaded by java 21): recompile with --release 21 and rerun the JDK 21 part.
cd "$(dirname "$0")"
while ! grep -q "CHAIN3 DONE" logs/chain3.log; do sleep 20; done
H=$PWD/docs-ts; W=$BUILD_SCRATCH/wad-20261010
for t in main off; do L=lib-main-h; [ $t = off ] && L=lib-prev-h
  docker run --rm --cpuset-cpus 6-7 -m 2g --user $(id -u):$(id -g) -v $W:/w -v $H/src:/src:ro eclipse-temurin:25-jdk sh -c "javac --release 21 -nowarn -cp '/w/$L/*' -d /w/w/cls-$t /src/Hunt.java 2>&1 | grep -v '^Note'"
done
cd $W/cwd
D=$H/scripts; B=main,off; n=3100
run() { s=$1; shift; echo "### $s $*"; nice -n 19 uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | grep -v "x.having" | cut -c1-500; }
{
for fl in tpch nulls skew; do n=$((n+1)); run docs_scn.py 50000 $fl $n $B 21 3; done
n=$((n+1)); run docs_oltp.py 50000 neg 1000 1000 $n $B 21
for kind in regular nulls dups irregular; do n=$((n+1)); run ts_scn.py $kind 100 720 $n $B 21; done
echo "### DONE21"
} > $H/logs/batch_docs21.log 2>&1
echo CHAIN4 DONE
