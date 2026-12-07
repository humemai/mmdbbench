#!/usr/bin/env bash
# Regression net on main ea180479d7: sets a b c d e on JDK 25 (+ a e on JDK 21). Same data.tsv/queries.jsonl/duck.jsonl as the baseline (extracted from
# ~/build-scratch/repros-archive/repros-outs-ts-sql-diff-20261018.tar.zst into ~/build-scratch/ts-diff-baseline-20261017); only arc.jsonl is rerun. Outputs out-ea180479d7/<set>[-jdk21]/.
set -u
cd "$(dirname "$0")"; LIB=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib; B=$HOME/build-scratch/ts-diff-baseline-20261017/ts-diff-20261017/out
one() { s=$1; jdk=$2; suf=$3; O=out-ea180479d7/$s$suf; mkdir -p $O; cp $B/$s/data.tsv $B/$s/queries.jsonl $B/$s/duck.jsonl $O/
  LIB=$LIB JDK=$jdk ./arc.sh ea180479d7-$s$suf $O $O/arc.jsonl > $O/run.log 2>&1; echo "arc $s$suf rc=$?"
  uv run --offline --no-project python -I compare.py $O > $O/compare.txt 2>&1; echo "set $s$suf: $(head -1 $O/compare.txt)"; }
for s in a b c d e; do one $s 25 ""; done
for s in a e; do one $s 21 -jdk21; done
echo finished
