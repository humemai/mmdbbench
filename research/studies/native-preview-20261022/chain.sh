#!/usr/bin/env bash
# native-preview chain (plain background shell, sleeps only): wait for the image build, build the wheel, then run the wheel parity as ONE quiet_build job.
H=$(cd "$(dirname "$0")" && pwd); cd $H
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
WT=$HOME/build-scratch/wt-native-preview; L=$HOME/build-scratch/native-lib/preview; OUT=$HOME/build-scratch/native-wheel-preview
until [ -e $L/build.done ] || ! kill -0 ${BUILD_PID:?} 2>/dev/null; do sleep 30; done
[ -f $L/libarcadedb.so ] || { echo "image build failed: see $L/build.log" > chain.stop; exit 1; }
python3 $WT/bindings/python/native-wheel/build_wheel.py --lib-dir $L --version 26.10.2a1 --engine 26.10.2 --out $OUT > wheel-build.out 2>&1
W=$(ls $OUT/dist/*.whl)
uvx auditwheel show "$W" > auditwheel.out 2>&1
NEED_GB=4 JOB_MEM_GB=6 $QB uv run --no-project --with "$W" --with pytest --with numpy --with requests --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql --with redis --with neo4j \
  python $H/parity_wheel.py --repo $WT --alias $H/alias --backend native --out $H/parity-wheel.tsv --cores 12-15 > parity-wheel.run.log 2>&1
echo CHAIN_DONE > chain.done
