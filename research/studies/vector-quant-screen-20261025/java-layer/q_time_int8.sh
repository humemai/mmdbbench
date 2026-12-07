#!/usr/bin/env bash
# q_time_int8.sh: laptop night-queue entry for the TIMED jvector INT8 arm (the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=<id> SCRIPT=q_time_int8.sh CELL=<cell>
# Times jv-FP32 and jv-INT8 of the int8 variant (jvector #709 head 575dcee1b) at their calibrated settings, ABBA, cores 6,7, the timed lock; results in layer1-out-int8/<cell>/ab/. REMOVE WHEN: run_ab_java.sh is removed.
export L1JVECTOR=int8
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "${CELL:?set CELL=sift128-100000 or dbpedia-openai3-1536-100000}"
