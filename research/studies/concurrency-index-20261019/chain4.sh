#!/bin/bash
# REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
# high-contention variant: seeds 1-30, 4 threads, 100 commits/thread, 4 keys; outputs out/N4-<kind>.txt
D=$(dirname $0); for k in "$@"; do $D/run.sh N $k 1 30 4 100 4; mv $D/out/N-$k.txt $D/out/N4-$k.txt; mv $D/out/N-$k.raw $D/out/N4-$k.raw; done; touch $D/out/N4.done
