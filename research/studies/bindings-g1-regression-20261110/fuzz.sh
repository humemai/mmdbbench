#!/usr/bin/env bash
set -u
H=$(cd "$(dirname "$0")" && pwd); mkdir -p $H/results-fuzz
for t in B=$BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/B-jvm C=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm; do
  n=${t%%=*}; d=${t#*=}
  env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I $H/fuzz_diff.py $d $H/results-fuzz/$n.json > $H/results-fuzz/$n.txt 2>&1 < /dev/null; echo "rc=$?" >> $H/results-fuzz/$n.txt
done
