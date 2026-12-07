#!/usr/bin/env bash
# the proof run: A = released 26.11.1 JVM wheel, B = candidate-3 JVM wheel (the regression), C = B with this branch's type_conversion.py and graph_batch.py overlaid. Cores 12-15 through quiet_build.sh.
set -u
H=$(cd "$(dirname "$0")" && pwd)
export G1_JVM_ARGS="-Xms480m -XX:ActiveProcessorCount=2"
T="A=$BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/A-jvm B=$BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/B-jvm C=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm"
G1_OUT=$H/results/profile bash $H/run.sh profile 7 $T
G1_OUT=$H/results/micro bash $H/run.sh micro 3 $T
G1_OUT=$H/results/mem10 G1_EXTRA="--calls 10" bash $H/run.sh mem 15 $T
G1_OUT=$H/results/mem1 G1_EXTRA="--calls 1" bash $H/run.sh mem 10 $T
echo "final.sh: done $(date -Is)"
