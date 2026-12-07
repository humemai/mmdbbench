#!/usr/bin/env bash
# REMOVE WHEN: the native-colres-ab-laptop study is finished. chain.sh (preparation, untimed, started once by hand): dry run 1 (round 0 only, no digest pins, declared NEED_GB=3) -> pin the digests -> dry run 2 (rounds 0..1, pins in force, NEED_GB from the
# peak RSS measured in run 1 + 1 GB). Both through quiet_build on cores 14,15 (dry.sh). Markers: CHAIN_DONE, CHAIN_FAILED.
cd "$(dirname "$0")"; H=$PWD; Q=$H/../../tools/quiet_build.sh; rm -rf dry1 dry; rm -f CHAIN_DONE CHAIN_FAILED; fail() { echo "chain failed at $1"; touch CHAIN_FAILED; exit 1; }
bash make_sums.sh
NEED_GB=3 JOB_MEM_GB=5 HEAVY_CPUS=14,15 DRY_OUT=$H/dry1 NROUNDS=0 bash "$Q" ./dry.sh > dry1.qb.out 2>&1
G=$(python3 -I pin_digests.py dry1) || fail pin
bash make_sums.sh; G=$(( (G + 1023) / 1024 + 1 ))
NEED_GB=$G JOB_MEM_GB=$((G + 2)) HEAVY_CPUS=14,15 DRY_OUT=$H/dry NROUNDS=1 bash "$Q" ./dry.sh > dry.qb.out 2>&1
for a in A B Z; do for k in 0 1; do grep -q '^CHECK ok cr' dry/$a.$k.txt || fail "dry $a.$k"; done; done
echo "NEED_GB=$G JOB_MEM_GB=$((G + 2))" > declared.txt; touch CHAIN_DONE
