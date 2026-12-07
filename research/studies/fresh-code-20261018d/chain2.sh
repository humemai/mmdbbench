#!/usr/bin/env bash
# REMOVE WHEN: candidates filed or dropped. Reruns of the GAV part with a post-mismatch diagnosis (view after 3 s, no view, fresh view). head x6, a2c54ef20f x1. Log: out/chain2.log
cd "$(dirname "$0")"
for t in d1 d2 d3 d4 d5 d6; do rm -rf ~/build-scratch/fresh-code-20261018d/db-*; ./run.sh P10256_CodePoints_Gav cdaade99c1 $t; done
rm -rf ~/build-scratch/fresh-code-20261018d/db-*; ./run.sh P10256_CodePoints_Gav a2c54ef20f e1
echo CHAIN DONE
