#!/usr/bin/env bash
# native-alloc: image -> wheel -> parity -> docs+graph probe (native-t1, native-t8), each as a quiet_build job; markers: image.done, parity.done, probe.done, chain.done
# 2026-10-22. Edit only by writing a new file and mv.
H=$(cd "$(dirname "$0")" && pwd); cd $H
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
WT=$HOME/build-scratch/wt-native-alloc; L=$HOME/build-scratch/native-lib/alloc; OUT=$HOME/build-scratch/native-wheel-alloc; W2=$HOME/build-scratch/native-alloc-scale
rm -f image.done parity.done probe.done chain.done; mkdir -p $L
NEED_GB=13 JOB_MEM_GB=14 $QB bash $WT/native-spike/scripts/preview-build.sh $L > image.out 2>&1
[ -f $L/build.done ] || { echo IMAGE_FAILED > chain.done; exit 1; }
cp $L/build.done image.done
rm -rf $OUT/dist
python3 $WT/bindings/python/native-wheel/build_wheel.py --lib-dir $L --version 26.10.2.dev0 --engine 26.10.2 --out $OUT > wheel-build.out 2>&1 || { echo WHEEL_FAILED > chain.done; exit 1; }
W=$(ls $OUT/dist/*.whl)
# the probe wheel is unpacked like the baseline run's (native-scale/nat)
rm -rf $W2/nat; mkdir -p $W2/nat $W2/db; (cd $W2/nat && unzip -q "$W")
rm -rf parity-wheel-xml
NEED_GB=4 JOB_MEM_GB=6 $QB uv run --no-project --python 3.12 --with "$W" --with pytest --with numpy --with requests --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql --with redis --with neo4j --with ladybug \
  python $WT/bindings/python/native-wheel/parity/parity_wheel.py --repo $WT --alias $WT/bindings/python/native-wheel/parity/alias --backend native --out $H/parity-wheel.tsv --cores 12-15 > parity-wheel.run.log 2>&1
tail -1 parity-wheel.tsv > parity.done
# docs + graph probe, same method as native-scale-20261022 (heap -Xmx8g, -XX:+PrintGC, cores 4-15 via quiet_build), T=1 and T=8
SP_ONLY="native-t1 native-t8" NEED_GB=12 JOB_MEM_GB=13 $QB bash $H/run_probe_dg.sh > probe.out 2>&1
date -Is > probe.done
echo CHAIN_DONE > chain.done
