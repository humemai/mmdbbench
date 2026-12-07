#!/usr/bin/env bash
# q_time_reopen.sh: laptop night-queue entry for the TIMED reopen study (README "Reopen, update and filter studies"; the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=<id> SCRIPT=q_time_reopen.sh CELL=<cell>
# Every arm (ad-NONE/INT8/BINARY/PQ<dim/8>, jv-FP32/PQ<dim/8>, lu-FP32/BBQ1) as a fresh JVM: load + open + first query + second + third, at its calibrated (ef, rerank), cores 6,7, the timed lock; results in layer1-out-ext/<cell>/ab-reopen/
# (DROPCACHE=1 in the environment: ab-reopen-cold/, page cache evicted before each run). REMOVE WHEN: run_ab_ext.sh is removed.
export STUDY=reopen
case ${CELL:?set CELL=} in *1536*) HEAP=${HEAP:-5g};; esac; export HEAP=${HEAP:-4g}
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_ext.sh" time "$CELL"
