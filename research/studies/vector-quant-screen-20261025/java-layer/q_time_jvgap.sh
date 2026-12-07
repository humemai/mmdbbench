#!/usr/bin/env bash
# q_time_jvgap.sh: laptop night-queue entry for the TIMED jvgap cells (README "ArcadeDB vs raw jvector after #11006 and #11103"; the queue runs scripts without arguments). Queue lines:
#   vector-quant-screen-20261025/java-layer OUT=jvgap-sift128-100k SCRIPT=q_time_jvgap.sh CELL=sift128-100000
#   vector-quant-screen-20261025/java-layer OUT=jvgap-dbpedia-100k SCRIPT=q_time_jvgap.sh CELL=dbpedia-openai3-1536-100000
# Times, on the jars of upstream main 614090f38f at each arm's calibrated (ef, rerank), lat / qps1 / qpsN, cores 6,7, the timed lock, default object headers:
#   sift128-100000: jv-FP32 ad-NONE ad-NONE-AA;  dbpedia-openai3-1536-100000: jv-FP32 ad-NONE jv-BQ ad-BINARY ad-NONE-AA   (-AA = the same arm run again: the A/A control)
# Results: layer1-out-main-614090f38f/<cell>/ab/ (ab.txt, arms.txt). REMOVE WHEN: run_ab_jvgap.sh is removed.
set -u; H=$(cd "$(dirname "$0")" && pwd); S=614090f38f
die() { echo "q_time_jvgap: $*" >&2; exit 4; }
case ${CELL:?set CELL=sift128-100000 or dbpedia-openai3-1536-100000} in
  sift128-100000) ARMS="jv-FP32 ad-NONE ad-NONE-AA"; HEAP=${HEAP:-4g};;
  dbpedia-openai3-1536-100000) ARMS="jv-FP32 ad-NONE jv-BQ ad-BINARY ad-NONE-AA"; HEAP=${HEAP:-5g};;
  *) die "cell '$CELL' is not pre-registered";; esac
[ -e "$H/jvgap-prep-$S-$CELL.OK" ] && [ -e "$H/jvgap-dry-$S.OK" ] || die "prep or dry OK marker missing for $S $CELL"
export L1MAIN=$S L1BINRR=1 ARMS HEAP CELL
exec bash "$H/run_ab_jvgap.sh" time "$CELL"
