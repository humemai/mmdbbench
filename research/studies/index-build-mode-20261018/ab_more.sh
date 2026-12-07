#!/usr/bin/env bash
# REMOVE WHEN: #10267's default-budget comparison has its ab.py verdict. Waits for the sweep's base-arm repair, then 14 more clean pairs.
cd "$(dirname "$0")"
until grep -q "FIX-BASE-DONE\|FIX-BASE ABORT" ../regression-sweep-cdaade99c1-20261018/fix-base.log 2>/dev/null; do sleep 120; done
./ab_build.sh default-vs-sorted-2 DEFAULT SORTED 14
python3 -I ../../tools/ab.py ab/default-vs-sorted-2.jsonl --noise "$HOME/build-scratch/laptop_noise.jsonl" > ab/default-vs-sorted-2.verdict.txt 2>&1
cat ab/default-vs-sorted-2.verdict.txt; echo AB-MORE-DONE
