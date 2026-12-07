#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
cd "$(dirname "$0")"
while ! grep -q "### DONE" docs-ts/logs/batch_docs.log; do sleep 20; done
H=$PWD/docs-ts; W=$BUILD_SCRATCH/wad-20261010
cd $W/cwd
run() { s=$1; shift; echo "### $s $*"; nice -n 19 uv run --no-config --with duckdb --with numpy python -W ignore -u $H/scripts/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | grep -v "x.having" | cut -c1-500; }
{ run docs_scn.py 50000 tpch 3001 main,off 25 1; run docs_scn.py 50000 tpch 3002 main,off 25 7; } > $H/logs/batch_docs_rerun.log 2>&1
cd - >/dev/null
export SRC=src2 JOPTS_EXTRA="-Dharness=/w/harness20k -Dbatch=true"
S=zipf,dupes,unicode,sparse,noedges,empty,harness
for a in "main 25" "prev 25" "main 21"; do
  TAG=batch20000s4 ./run.sh $a ScaleGraphDiff $S 20000 4
  TAG=batchstar3000 ./run.sh $a ScaleGraphDiff star 3000 4
done
echo CHAIN3 DONE
