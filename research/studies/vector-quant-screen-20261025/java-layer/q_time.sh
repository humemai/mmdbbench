#!/usr/bin/env bash
# q_time.sh: laptop night-queue entry for the TIMED layer 1 (the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=<label> SCRIPT=q_time.sh CELL=<cell>   (OUT only names the queue id; env.sh sets the real output dir)
# REMOVE WHEN: run_ab_java.sh is removed.
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_java.sh" time "${CELL:?set CELL=sift128-100000 or dbpedia-openai3-1536-100000}"
