#!/usr/bin/env bash
# REMOVE WHEN: this sweep's base arm is complete and SUMMARY.md is written (2026-10-18). The O jars (a77e4fef37) were swept by
# mistake before this sweep ran, so every base-arm run of chains g, h, i and post2 (crash hunt, reruns) exited 125: 140 outputs.
# Waits for the #10267 clean A/B (it needs the laptop quiet), downloads O's jars from CI run 39122065316, deletes the failed
# outputs (queue.sh skips any output that exists), reruns those steps (only the missing base runs execute), then the summary.
set -u
S=$(cd "$(dirname "$0")" && pwd); cd "$S"; H=$HOME/build-scratch
until grep -q AB-CHAIN-DONE "$S/../index-build-mode-20261018/ab_chain.log" 2>/dev/null; do sleep 120; done
until [ "$(gh run view 39122065316 -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
L=$H/jars-a77e4fef37/arcadedb-lib; [ -f "$L/BUILD-INFO.txt" ] || gh run download 39122065316 -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "$L"
grep -q a77e4fef37 "$L/BUILD-INFO.txt" || { echo "FIX-BASE ABORT: the downloaded jars are not a77e4fef37"; exit 1; }
n=0; for f in $(grep -l "^# exit 125" -r out); do b=${f%.txt}; rm -f "${b:?}.txt" "${b:?}.raw" "${b:?}.stderr" "${b:?}.write"; n=$((n+1)); done
echo "removed $n failed base outputs"
taskset -c 10-11 ./chain-g.sh >> chain-g.log 2>&1; echo "chain-g rc=$?"
taskset -c 10-11 ./chain-h.sh >> chain-h.log 2>&1; echo "chain-h rc=$?"
taskset -c 10-11 ./chain-i.sh >> chain-i.log 2>&1; echo "chain-i rc=$?"
taskset -c 10-11 ./post2.sh >> post2.log 2>&1; echo "post2 rc=$?"
left=$(grep -l "^# exit 125" -r out | wc -l); echo "failed outputs left: $left"
python3 compare_sweep.py > cmp.txt 2>&1; echo "compare rc=$?"
python3 classify.py > classify.txt 2>&1; echo "classify rc=$?"
python3 make_summary.py > /dev/null 2>&1; echo "summary rc=$? $(ls SUMMARY*.md 2>/dev/null | tr '\n' ' ')"
echo FIX-BASE-DONE
