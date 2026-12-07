#!/usr/bin/env bash
# REMOVE WHEN: PR #10303 (fix for our #10263) is merged and verified. Pre-verification on head 95fb7a8079 against main cdaade99c1 (the main
# runs of #10263's issue-runs.sh are reused), JDK 25 and 21, cores 8-11: EdgeListCrossDelete seeds 1-40, and GavCrossDelete (40 vertices,
# with updates) seeds 1-40 without a view and 1-30 with each view mode. Waits for #10267's extra A/B (the laptop must be quiet for it).
# usage: run.sh [RUN] [SHA10]
H=$(cd "$(dirname "$0")" && pwd); G=$H/../gav-crossdelete-20261018; RUN=${1:-39133965398}; P=${2:-95fb7a8079}
until grep -q AB-MORE-DONE "$H/../index-build-mode-20261018/ab_more.log" 2>/dev/null; do sleep 120; done
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
L=$HOME/build-scratch/jars-$P/arcadedb-lib; [ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
cd "$G" && SHAS="$P" ./issue-runs.sh
./run.sh $P 25 none 1 40; ./run.sh $P 21 none 1 40; ./run.sh $P 25 SYNCHRONOUS 1 30; ./run.sh $P 25 ASYNCHRONOUS 1 30
echo PV103-DONE
