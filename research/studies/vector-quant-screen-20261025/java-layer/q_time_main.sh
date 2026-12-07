#!/usr/bin/env bash
# q_time_main.sh: laptop night-queue entry for the TIMED main variant (README "Main variant"; the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=<id> SCRIPT=q_time_main.sh CELL=<cell>
# Times ad-NONE ad-INT8 ad-BINARY ad-PQ<dim/8> jv-FP32 jv-BQ jv-PQ<dim/8> on the jars of upstream main (L1MAIN, default f8ae3a8e7f) at their calibrated (ef, rerank), lat / qps1 / qpsN, cores 6,7, the timed lock; results in
# layer1-out-main-<sha10>/<cell>/ab/. REMOVE WHEN: run_ab_java.sh is removed.
export L1MAIN=${L1MAIN:-f8ae3a8e7f}
case ${CELL:?set CELL=sift128-100000 or dbpedia-openai3-1536-100000} in *1536*) HEAP=${HEAP:-5g};; esac; export HEAP=${HEAP:-4g}
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "$CELL"
