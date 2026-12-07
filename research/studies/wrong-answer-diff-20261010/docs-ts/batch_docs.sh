#!/usr/bin/env bash
# Reduced re-run of the 20261008 documents / time series batch: main 89100cb279 ("main") against fd407f1bc0 ("off" = previous build), JDK 25 and a few on JDK 21, new seeds.
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
H=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/wrong-answer-diff-20261010/docs-ts
W=$BUILD_SCRATCH/wad-20261010
D=$H/scripts
while ! grep -q "CHAIN2 DONE" $H/../logs/chain2.log 2>/dev/null; do sleep 20; done
cd $W/cwd
# compile the driver against each build
for t in main off; do L=lib-main-h; [ $t = off ] && L=lib-prev-h
  docker run --rm --cpuset-cpus 6-7 -m 2g --user $(id -u):$(id -g) -v $W:/w -v $H/src:/src:ro eclipse-temurin:25-jdk sh -c "javac -nowarn -cp '/w/$L/*' -d /w/w/cls-$t /src/Hunt.java 2>&1 | grep -v '^Note'"
done
run() { s=$1; shift; echo "### $s $*"; nice -n 19 uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | grep -v "x.having" | cut -c1-500; }
B=main,off
n=3000
for fl in tpch nulls edge skew; do for bk in 1 7; do n=$((n+1)); run docs_scn.py 50000 $fl $n $B 25 $bk; done; done
n=$((n+1)); run docs_scn.py 300000 tpch $n $B 25 11
for m in neg seq sparse; do n=$((n+1)); run docs_oltp.py 50000 $m 1000 1000 $n $B 25; done
n=$((n+1)); run idx_scn.py 3000 sparse $n $B 25; n=$((n+1)); run idx_scn.py 3000 seq $n $B 25
for k in 1 2; do n=$((n+1)); run churn_scn.py 150 $n $B 25; done
for kind in regular edge nulls ooo hot dups skew irregular; do n=$((n+1)); case $kind in hot) h=21;nn=360;; edge) h=20;nn=720;; *) h=100;nn=720;; esac; run ts_scn.py $kind $h $nn $n $B 25; done
n=$((n+1)); run ts_scn.py regular 100 2160 $n $B 25 obj
n=$((n+1)); run ts_doc.py regular 20 400 $n $B 25
for k in 1 2; do n=$((n+1)); run merge_scn.py 8 4000 50 $n $B 25 1; done
n=$((n+1)); run dec_scn.py 200000 $n $B 25
n=$((n+1)); run dbl_scn.py 20000 $n $B 25
echo "### JDK21"
for fl in tpch nulls skew; do n=$((n+1)); run docs_scn.py 50000 $fl $n $B 21 3; done
n=$((n+1)); run docs_oltp.py 50000 neg 1000 1000 $n $B 21
for kind in regular nulls dups irregular; do n=$((n+1)); run ts_scn.py $kind 100 720 $n $B 21; done
echo "### DONE"
