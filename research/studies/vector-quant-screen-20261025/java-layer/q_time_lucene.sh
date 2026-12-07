#!/usr/bin/env bash
# q_time_lucene.sh: laptop night-queue entry for the TIMED Lucene study (README "Lucene arms and build time study"; the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=<id> SCRIPT=q_time_lucene.sh CELL=<cell>
# Times jv-FP32, jv-PQ<dim/8>, jv-PQ<dim/4>, lu-FP32, lu-BBQ1, lu-BBQ2, lu-SQ8 at their calibrated (E, R), lat / qps1 / qpsN, cores 6,7, the timed lock; results in layer1-out-lucene/<cell>/ab-lucene/. REMOVE WHEN: run_ab_java.sh is removed.
export L1LUCENE=1 STUDY=lucene
case ${CELL:?set CELL=} in *1536*) HEAP=${HEAP:-5g};; esac; export HEAP=${HEAP:-4g}
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "$CELL"
