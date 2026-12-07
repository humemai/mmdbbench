#!/usr/bin/env bash
# chain3 with version 26.10.2.dev1 (the owner convention A.B.C.devN): wait for the measurement, rebuild the wheel, parity as one quiet_build job, regenerate the README, commit.
H=$(cd "$(dirname "$0")" && pwd); cd $H
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
WT=$HOME/build-scratch/wt-native-preview; L=$HOME/build-scratch/native-lib/preview; OUT=$HOME/build-scratch/native-wheel-preview
until [ -e measure.done ]; do sleep 30; done
rm -rf $OUT/dist parity-wheel-xml
python3 $WT/bindings/python/native-wheel/build_wheel.py --lib-dir $L --version 26.10.2.dev1 --engine 26.10.2 --out $OUT > wheel-build.out 2>&1
W=$(ls $OUT/dist/*.whl); uvx auditwheel show "$W" > auditwheel.out 2>&1
NEED_GB=4 JOB_MEM_GB=6 $QB uv run --no-project --with "$W" --with pytest --with numpy --with requests --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql --with redis --with neo4j \
  python $H/parity_wheel.py --repo $WT --alias $H/alias --backend native --out $H/parity-wheel.tsv --cores 12-15 > parity-wheel.run.log 2>&1
python3 mkreadme.py
N=$HOME/repos/humemai/arcadedb-embedded-python/.notes; B=bench/repros/native-preview-20261022
git -C $N add -f $B/README.md $B/chain4.sh $B/parity-wheel.tsv $B/auditwheel.out $B/wheel-build.out $B/measure-summary.txt $B/measure-out $B/summarize.py $B/measure.sh $B/chain2.sh
git -C $N commit -q -m "native-preview: wheel parity (libraries in _native/) and compatibility vs v3 measurement

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | tail -1
echo CHAIN3_DONE > chain4.done
