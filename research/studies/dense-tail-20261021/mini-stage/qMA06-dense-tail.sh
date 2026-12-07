#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped. NOT INSTALLED (design only, 2026-10-21).
# qMA06. mini A/B stage 6 of 7: dense search tail under page-cache pressure (old 26.10.2 vs newest main vs main with freePageRAM 10 / 2) on the P cores. Estimate 3.5 h (see DESIGN.md).
# Same convention as qMA01..05 (mini-ab-prep/stages): waits for the previous marker, EXIT trap writes this stage's marker, every ABORT/SKIP hands on.
# Install = copy this folder's mini-stage/ to ~/ab-2610/repros/dense-tail-20261021/mini-stage/ plus the 1M SIFT files to ~/ab-2610/scratch/dense1m (sift_train.npy, sift_test.npy), and this file to ~/stages-2610p/. Never edit while it runs.
set -u
ID=qMA06
S=$HOME/STATUS.txt
while ! grep -qx "qMA05 ALL-DONE" "$S" 2>/dev/null; do sleep 60; done
. "$HOME/ab-2610/lib/stage_lib.sh"
trap 'stop_sampler; echo "$ID ALL-DONE" >> "$S"' EXIT
prelude "dense search tail under page-cache pressure: 26.10.2 vs newest main vs main with freePageRAM 10/2" || exit 0
export DT_NOISE=$NOISE
job dense_tail "$AB/repros/dense-tail-20261021/mini-stage/dense_tail_ab.sh"
say "$ID finished"   # the EXIT trap writes the marker
