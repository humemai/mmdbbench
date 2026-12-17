#!/usr/bin/env bash
# The runs of the 2026-12-17 diagnosis: no-writer baselines, then heavy cells. Run under: systemd-run --user --scope -p MemoryMax=6G nice -n 10 bash chain.sh
set -u
cd "$(dirname "${BASH_SOURCE[0]}")"
bash run.sh 21 100000 base a
bash run.sh 25 20000 base a
for t in a b c d; do bash run.sh 25 20000 cell $t; done
for t in a b c; do bash run.sh 21 100000 cell $t; done
