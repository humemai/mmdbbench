#!/usr/bin/env bash
# REMOVE WHEN: the bindings speed study (README.md here) is finished. dry.sh: the UNTIMED dry run of the ported study (README amendment 2026-10-30), no timing claims. Queue line (MEASURE 0, NEED 4, JOB_MEM 5, cores 14,15):
#   cd <this folder> && ./dry.sh > dry.log 2>&1 && grep -q '^DRY OK' dry.log && rm -f <skip marker>
# Every pair of plan.sh (tiers 1, 2, 3, 5) on BOTH packages (native first) at small sizes (BIG=20000, MID=5000 rows), round 0 only (-n 0 -m 0: two runs per pair), cores 14,15, NIGHT_DRY=1 (no gates), a throwaway lock, a 2 GiB heap cap (DRY_HEAP_MB),
# output in dry/. First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up). Checks afterwards, untimed: the number of A/B runs is as expected, EVERY run has `CHECK ok` and a RESULT line, ab.txt exists
# per pair (to_jsonl.py + ab.py ran). Exit 0 and `DRY OK` only then; any failure exits nonzero (the marker stays).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/bindings-ab-laptop-dry.lock BIG=${BIG:-20000} MID=${MID:-5000} DRY_HEAP_MB=${DRY_HEAP_MB:-2048} ROUNDS=0 MAX=0 NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
rm -rf "$OUT" && mkdir -p "$OUT" || exit 1
bash "$H/run_ab.sh"; rc=$?
[ "$rc" = 0 ] || { echo "DRY FAIL: run_ab.sh rc=$rc"; exit 1; }
want=$(( $(BIG=$BIG MID=$MID "$H/plan.sh" list | wc -l) * 2 * 2 )); have=$(ls "$OUT"/*/*/[AB].0.txt 2> /dev/null | wc -l)
[ "$have" = "$want" ] || { echo "DRY FAIL: $have runs of $want expected"; exit 1; }
bad=0; for f in "$OUT"/*/*/[AB].0.txt; do grep -aq '^CHECK ok' "$f" && grep -aq '^RESULT' "$f" || { echo "DRY FAIL: no CHECK ok / RESULT in $f (log: ${f%.txt}.log)"; bad=1; }; done
for d in "$OUT"/*/*/; do [ -s "$d/ab.txt" ] || { echo "DRY FAIL: no ab.txt in $d"; bad=1; }; done
[ "$bad" = 0 ] || exit 1
echo "DRY OK: $have runs, every one CHECK ok with RESULT lines (no number of this run is a timing)"
