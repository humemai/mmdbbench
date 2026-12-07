#!/usr/bin/env bash
# the proof run on the FINAL bytes (black/isort applied): A = released 26.11.1 JVM wheel, B2 = candidate-3 JVM wheel copied (hard links) to the path C lives at, C = B2 with this branch's type_conversion.py and graph_batch.py.
# Run 1 (results-run1) compared C with B at the wheel's own path. B2 is the control for "C lives in a copy of the tree": B2 and C differ in exactly two files. B2's pre-load RSS equals B's (221 MiB in both runs), so the copy path is not what lowers C's (about 200 MiB): the pre-load level is read after one warm-up load of the same shape, and C's smaller blocks leave less behind; the absolute peak is the figure to compare.
set -u
H=$(cd "$(dirname "$0")" && pwd)
export G1_JVM_ARGS="-Xms480m -XX:ActiveProcessorCount=2"
for t in B=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/B2-jvm C=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm; do n=${t%%=*}; d=${t#*=}; env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I $H/check_new_tests.py $d > $H/results-fuzz/check-$n.txt 2>&1 < /dev/null; echo "rc=$?" >> $H/results-fuzz/check-$n.txt; done
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I $H/fuzz_diff.py $BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm $H/results-fuzz/C-final.json > $H/results-fuzz/C-final.txt 2>&1 < /dev/null; echo "rc=$?" >> $H/results-fuzz/C-final.txt
T="A=$BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/A-jvm B=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/B2-jvm C=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm"
G1_OUT=$H/results-final/profile bash $H/run.sh profile 7 $T
G1_OUT=$H/results-final/micro bash $H/run.sh micro 3 $T
G1_OUT=$H/results-final/mem10 G1_EXTRA="--calls 10" bash $H/run.sh mem 15 $T
G1_OUT=$H/results-final/mem1 G1_EXTRA="--calls 1" bash $H/run.sh mem 10 $T
echo "final2.sh: done $(date -Is)"
