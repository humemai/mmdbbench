#!/usr/bin/env bash
# q_time_int8.sh: laptop night-queue entry for the TIMED jvector INT8 re-run (the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/jv-int8-r934c13 OUT=<id> SCRIPT=q_time_int8.sh CELL=<cell>
# Times jv-FP32 and jv-INT8 of the re-pinned build (jvector #709 head 934c13a151) at their calibrated settings, ABBA, cores 6,7, the timed lock; results in layer1-out-int8-r934c13/<cell>/ab/. Copy of ../java-layer/q_time_int8.sh.
# REMOVE WHEN: run_ab_java.sh is removed.
# a confirmatory rerun (queue id ...-r2, README) writes its own ab-r2/ dir: same arms, pins and rule, never the first run's ab/
case "${OUT:-}" in *-r2) export ABDIR=ab-r2;; esac
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "${CELL:?set CELL=sift128-100000, dbpedia-openai3-1536-100000, dbpedia-openai3-768-100000 or dbpedia-openai3-256-100000}"
