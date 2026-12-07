#!/usr/bin/env zsh
# REMOVE WHEN: PR #10366 (fixes our #10350) is pre-verified and, after its merge, verified. Correctness only (cores 2-3 and 8-9, the laptop sweep times on 6-7).
cd "$(dirname "$0")"; S=9badf1e16c
for J in 25 21; do
  for Q in wcc scc; do for M in SYNCHRONOUS ASYNCHRONOUS; do CPUS=2-3 zsh runG.sh $S $J GavTransientDeleted pv10366-$Q-$M "-Dpad=20000 -Dmode=$M -Dquery=$Q" 30; done; done
  CPUS=8-9 ./run.sh $S $J SYNCHRONOUS 100 199 30 0
  CPUS=8-9 ./run.sh $S $J SYNCHRONOUS 100 199 30 0
done
echo PV10366-DONE
