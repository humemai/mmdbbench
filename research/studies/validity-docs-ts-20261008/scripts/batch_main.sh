#!/usr/bin/env bash
# 2026-10-08: official 26.10.1 (off) against main af4ce03048, JDK 25 (many seeds) and JDK 21 (fewer); run from a neutral cwd
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/validity-docs-ts-20261008/scripts
cd $BUILD_SCRATCH/validity-20261008/cwd
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | grep -v "x.having" | cut -c1-500; }
B=main,off
n=900
for fl in tpch nulls edge skew; do for k in 1 2 3 4; do n=$((n+1)); bk=$(( (k==1)*1 + (k==2)*3 + (k==3)*7 + (k==4)*11 )); run docs_scn.py 50000 $fl $n $B 25 $bk; done; done
for k in 1 2; do n=$((n+1)); run docs_scn.py 300000 tpch $n $B 25 11; done
for m in neg seq sparse; do for k in 1 2 3; do n=$((n+1)); run docs_oltp.py 50000 $m 1000 1000 $n $B 25; done; done
for k in 1 2 3; do n=$((n+1)); run idx_scn.py 3000 sparse $n $B 25; n=$((n+1)); run idx_scn.py 3000 seq $n $B 25; done
for k in 1 2 3 4; do n=$((n+1)); run churn_scn.py 150 $n $B 25; done
for kind in regular edge nulls ooo hot dups skew irregular; do for k in 1 2 3; do n=$((n+1)); case $kind in hot) h=21;nn=360;; edge) h=20;nn=720;; *) h=100;nn=720;; esac; run ts_scn.py $kind $h $nn $n $B 25; done; done
for k in 1 2; do n=$((n+1)); run ts_scn.py regular 100 2160 $n $B 25 obj; done
for k in 1 2; do n=$((n+1)); run ts_doc.py regular 20 400 $n $B 25; done
for k in 1 2 3; do n=$((n+1)); run merge_scn.py 8 4000 50 $n $B 25 1; done
n=$((n+1)); run sorted_scn.py 50000 $n tpch main 25 sorted,default
n=$((n+1)); run sorted_scn.py 50000 $n nulls main 25 sorted,default
n=$((n+1)); run dec_scn.py 200000 $n $B 25 2>&1
n=$((n+1)); run dbl_scn.py 20000 $n $B 25
echo "### JDK21"
for fl in tpch nulls edge skew; do n=$((n+1)); run docs_scn.py 50000 $fl $n $B 21 3; done
for m in neg sparse; do n=$((n+1)); run docs_oltp.py 50000 $m 1000 1000 $n $B 21; done
n=$((n+1)); run idx_scn.py 3000 sparse $n $B 21
n=$((n+1)); run churn_scn.py 150 $n $B 21
for kind in regular edge nulls ooo hot dups skew irregular; do n=$((n+1)); case $kind in hot) h=21;nn=360;; edge) h=20;nn=720;; *) h=100;nn=720;; esac; run ts_scn.py $kind $h $nn $n $B 21; done
n=$((n+1)); run merge_scn.py 8 4000 50 $n $B 21 2
echo "### DONE"
