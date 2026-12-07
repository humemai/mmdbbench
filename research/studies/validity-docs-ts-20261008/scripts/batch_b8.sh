#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b7.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_b6.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_b5.sh')" -gt 0 ]; do sleep 5; done
W=$BUILD_SCRATCH/hunt-validity-docs-ts
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
for b in main off; do
  PK=$W/pkg; [ $b = off ] && PK=$W/pkg-off
  echo "### lane_stack_diff $b"
  LSD_PKG=$PK LSD_RUN=$W/run-lane-stack-$b systemd-run --user --scope -q -p MemoryMax=2400M -p MemorySwapMax=0 taskset -c 6-7 uv run --no-config --with duckdb --with numpy --with pandas --with pyarrow --with "jpype1>=1.5.0" python -W ignore -u $D/lane_stack_diff.py 2>&1 | grep -v "^WARNING\|INFO\|Truffle\|polyglot\|JVMCI\|graalvm" | cut -c1-400
  rm -rf $W/run-lane-stack-$b
done
