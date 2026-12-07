#!/usr/bin/env bash
set -u
H=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/bindings-g1-regression-20261110/work; mkdir -p $W $H/results-phases
for t in A=$BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/A-jvm C=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm; do
  n=${t%%=*}; d=${t#*=}; rm -rf $W/ph-$n; mkdir -p $W/ph-$n
  ( cd $W/ph-$n && env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_JVM_ARGS="-Xms480m -XX:ActiveProcessorCount=2" uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I $H/mem_phases.py --tree $d --db $W/ph-$n/db > $H/results-phases/$n.txt 2> $H/results-phases/$n.err < /dev/null ); echo "rc=$?" >> $H/results-phases/$n.txt
  rm -rf $W/ph-$n
done
