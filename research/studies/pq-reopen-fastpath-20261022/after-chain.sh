#!/usr/bin/env bash
# after-chain.sh: pkg -> targeted tests -> after-measurement -> full vector-package tests; each step queues through quiet_build.sh
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-reopen-fastpath-20261022; Q=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export NEED_GB=10
$Q $N/engine-build.sh pkg
$Q $N/engine-build.sh targeted
until grep -q "before DONE" $N/work/before.out; do sleep 20; done
if [ -d $N/work/after-lib ]; then
  # PRODUCT-after: built by the fixed engine; the old-format index (built by the baseline engine) and NONE reopen on the fixed engine too
  $Q $N/measure.sh after $N/work/after-lib "PRODUCT" PRODUCT:PRODUCT-after PRODUCT:PRODUCT-before NONE:NONE-before
fi
$Q $N/engine-build.sh full
echo CHAIN-DONE
