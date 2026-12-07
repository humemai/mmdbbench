#!/usr/bin/env bash
# q_time.sh: laptop night-queue entry for the TIMED layer 2 (the queue runs scripts without arguments). QUEUED 2026-10-27 (decision cells). Queue line: vector-quant-screen-20261025/layer2 OUT=<label> SCRIPT=q_time.sh CELL=<cell>
# REMOVE WHEN: run_ab_l2.sh is removed.
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab_l2.sh" time "${CELL:?set CELL=sift128-100000 or dbpedia-openai3-1536-100000}"
