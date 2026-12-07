#!/usr/bin/env bash
# untimed 1M figure, JVM wheel: before = main wheel tree (jvm-A), after = this PR's tree. One run each; quiet_build holds the budget. Markers: JVM1M_DONE / JVM1M_FAILED in this folder.
H=$(cd "$(dirname "$0")" && pwd); OUT=$H/out; mkdir -p $OUT
A=$HOME/build-scratch/insert-many-temporal-ab/x/jvm-A; B=${B_TREE:-$HOME/build-scratch/mixed-chunk/jvm-tree}
run() { env -u PYTHONPATH PYTHONPATH=$1 ARCADEDB_JVM_ARGS=-Xmx4g taskset -c 8-15 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with jpype1==1.7.1 python $H/bench_1m.py jvm $2 $3 2>&1 | grep -a '^RESULT'; }
{ echo "before (main wheel, ts per row):"; run $A ts 1000000
  echo "after (this PR, ts per row):"; run $B ts 1000000
  echo "reference (this PR, no ts):"; run $B plain 1000000; } > $OUT/jvm1m.txt 2>&1 && touch $H/JVM1M_DONE || touch $H/JVM1M_FAILED
