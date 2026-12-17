#!/usr/bin/env bash
# The runs of the 2026-12-17 diagnosis: no-writer baselines, then heavy cells. Run under: systemd-run --user --scope -p MemoryMax=6G nice -n 10 bash chain.sh
set -u
cd "$(dirname "${BASH_SOURCE[0]}")"
fail_base=0; fail_cell=0
bash run.sh 21 100000 base a || fail_base=$((fail_base+1))
bash run.sh 25 20000 base a || fail_base=$((fail_base+1))
for t in a b c d; do bash run.sh 25 20000 cell $t || fail_cell=$((fail_cell+1)); done
for t in a b c; do bash run.sh 21 100000 cell $t || fail_cell=$((fail_cell+1)); done
if [ "$fail_base" -gt 0 ]; then echo "chain: FAILED, $fail_base baseline run(s) failed (no complete comparison)" >&2; exit 1; fi
if [ "$fail_cell" -gt 0 ]; then echo "chain: PARTIAL, $fail_cell cell run(s) failed" >&2; exit 2; fi
echo "chain: complete"
