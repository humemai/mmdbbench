#!/usr/bin/env bash
# q_time_main_svg.sh: laptop night-queue entry for the TIMED storeVectorsInGraph arm (README "storeVectorsInGraph arm"; the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=main-svg-sift128-100k SCRIPT=q_time_main_svg.sh CELL=sift128-100000
# Times jv-FP32, ad-NONE and ad-NONE-SVG on the jars of upstream main (L1MAIN, default f8ae3a8e7f) at their calibrated (ef, rerank), lat / qps1 / qpsN, cores 6,7, the timed lock, in the NEW result dir layer1-out-main-<sha10>/<cell>/ab-svg/
# (the finished ab/ of the main variant is not touched); classes target-main-<sha10>-svg (L1SVG=1). REMOVE WHEN: run_ab_java.sh is removed.
export L1MAIN=${L1MAIN:-f8ae3a8e7f} L1SVG=1 ARMS="jv-FP32 ad-NONE ad-NONE-SVG" ABDIR=ab-svg
case ${CELL:-sift128-100000} in sift128-100000) ;; *) echo "q_time_main_svg.sh: only sift128-100000 is pre-registered" >&2; exit 4;; esac; export CELL=${CELL:-sift128-100000} HEAP=${HEAP:-4g}
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "$CELL"
