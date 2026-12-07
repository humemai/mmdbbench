#!/usr/bin/env bash
# REMOVE WHEN: candidates filed or dropped. Reruns for the one flaky GAV line (head x3, a2c54ef20f x4) and the v5 view-create question (e5040d0339). One container at a time, cores 4-7. Log: out/chain.log
cd "$(dirname "$0")"
for t in r2 r3 r4; do rm -rf ~/build-scratch/fresh-code-20261018d/db-*; ./run.sh P10256_CodePoints_Gav cdaade99c1 $t; done
for t in b1 b2 b3 b4; do rm -rf ~/build-scratch/fresh-code-20261018d/db-*; ./run.sh P10256_CodePoints_Gav a2c54ef20f $t; done
rm -rf ~/build-scratch/fresh-code-20261018d/db-*; ./run.sh P10253_ViewsStringStored e5040d0339
echo CHAIN DONE
