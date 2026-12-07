#!/usr/bin/env bash
# REMOVE WHEN: this sweep's SUMMARY.md has every case (2026-10-18). 21 repro folders whose programs this sweep's case lists run were
# archived at 15:3x KST before the main pass reached them (the archive check read scripts, not list-*.txt): 126 outputs say
# "Could not find or load main class". The folders are restored; this waits for #10267's extra A/B pairs (quiet laptop), deletes
# those outputs, reruns the main pass and the follow-ups (both skip what exists, so only those cases run), then the summary.
set -u
S=$(cd "$(dirname "$0")" && pwd); cd "$S"
until grep -q AB-MORE-DONE "$S/../index-build-mode-20261018/ab_more.log" 2>/dev/null; do sleep 120; done
n=0; for f in $(grep -rl "Could not find or load main class\|ClassNotFoundException: *$" out --include='*.stderr'); do b=${f%.stderr}; rm -f "${b:?}.txt" "${b:?}.raw" "${b:?}.stderr"; n=$((n+1)); done
echo "removed $n outputs of cases whose source was archived"
taskset -c 10-11 ./run-full.sh >> run-full.log 2>&1; echo "run-full rc=$?"
taskset -c 10-11 ./post2.sh >> post2.log 2>&1; echo "post2 rc=$?"
left=$(grep -rl "Could not find or load main class\|ClassNotFoundException: *$" out --include='*.stderr' | wc -l); echo "class-not-found outputs left: $left"
python3 compare_sweep.py > cmp.txt 2>&1; echo "compare rc=$?"; python3 classify.py > classify.txt 2>&1; echo "classify rc=$?"; python3 make_summary.py > /dev/null 2>&1; echo "summary rc=$?"
echo FIX-CASES-DONE
