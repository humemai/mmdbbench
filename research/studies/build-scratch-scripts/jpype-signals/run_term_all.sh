#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
for b in "$@"; do for jdk in 21 25; do $S/run_term.sh $b $jdk; done; done
echo ALL-DONE "$@" $(date -Is)
