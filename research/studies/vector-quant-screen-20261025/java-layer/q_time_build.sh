#!/usr/bin/env bash
# q_time_build.sh: laptop night-queue entry for the TIMED build time study (README "Lucene arms and build time study"). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=<id> SCRIPT=q_time_build.sh CELL=<cell>
# Index BUILD and INGEST of every arm (jv, ad, lu) as one fresh JMH SingleShotTime JVM each, cores 6,7, the timed lock, ABBA rounds: NROUNDS 7 (round 0 dropped), up to MAXR 11 until every figure has MINCLEAN 7 clean pairs
# (env knobs NROUNDS 7, MAXR 11, MINCLEAN 7: ab.py gives no verdict below 7 clean pairs; ARMS or BUILD_SET=core to narrow the arm list). Also records peak RSS and process CPU per build. Results in layer1-out-lucene/<cell>/ab-build/. REMOVE WHEN: run_ab_java.sh is removed.
export L1LUCENE=1 STUDY=build
case ${CELL:?set CELL=} in *1536*) HEAP=${HEAP:-5g};; esac; export HEAP=${HEAP:-4g}
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "$CELL"
