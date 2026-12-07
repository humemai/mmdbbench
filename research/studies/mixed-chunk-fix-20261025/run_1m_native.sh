#!/usr/bin/env bash
# untimed 1M figure, native wheel: before = the head of #514 (wt-native-colstr, python sources) , after = this PR's worktree, both on the #514 native library (native-lib/colstr). One run each; quiet_build holds the budget. Markers: NATIVE1M_DONE / NATIVE1M_FAILED in this folder.
H=$(cd "$(dirname "$0")" && pwd); OUT=$H/out; mkdir -p $OUT
A=$HOME/build-scratch/wt-native-colstr/bindings/python/src; B=$HOME/build-scratch/wt-mixed-native/bindings/python/src
run() { env -u PYTHONPATH PYTHONPATH=$1 ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/colstr/libarcadedb.so taskset -c 8-15 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with jpype1==1.7.1 python $H/bench_1m.py native $2 $3 2>&1 | grep -a '^RESULT'; }
{ echo "before (head of #514, ts per row):"; run $A ts 1000000
  echo "after (this PR, ts per row):"; run $B ts 1000000
  echo "reference (this PR, no ts):"; run $B plain 1000000; } > $OUT/native1m.txt 2>&1 && touch $H/NATIVE1M_DONE || touch $H/NATIVE1M_FAILED
