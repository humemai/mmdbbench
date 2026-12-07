#!/usr/bin/env bash
# native-parity: rebuild the wheel from branch native-parity with the existing preview library, run parity against the installed wheel as one quiet_build job.
H=$(cd "$(dirname "$0")" && pwd); cd $H
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
WT=$HOME/build-scratch/wt-native-parity; L=$HOME/build-scratch/native-lib/preview; OUT=$HOME/build-scratch/native-wheel-parity
rm -rf $OUT/dist parity-wheel-xml
python3 $WT/bindings/python/native-wheel/build_wheel.py --lib-dir $L --version 26.10.2.dev0 --engine 26.10.2 --out $OUT > wheel-build.out 2>&1 || { echo BUILD_FAILED > run.done; exit 1; }
W=$(ls $OUT/dist/*.whl)
NEED_GB=4 JOB_MEM_GB=6 $QB uv run --no-project --python 3.12 --with "$W" --with pytest --with numpy --with requests --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql --with redis --with neo4j --with ladybug \
  python $WT/bindings/python/native-wheel/parity/parity_wheel.py --repo $WT --alias $WT/bindings/python/native-wheel/parity/alias --backend native --out $H/parity-wheel.tsv --cores 12-15 > parity-wheel.run.log 2>&1
tail -1 parity-wheel.tsv > run.done
