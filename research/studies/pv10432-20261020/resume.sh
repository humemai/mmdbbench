#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. Resumes run.sh after its transient-delete part (the session restart of 2026-10-20 15:1x KST killed it there): the
# GavAlgoFuzz seeds and the within-run A/B, same commands as run.sh.
P=$(cd "$(dirname "$0")" && pwd); R=$P/..; H=${H:?}
OV=$R/gav-overlay-cost-20261020; GF=$R/gav-algo-fuzz-20261019
rm -f "$GF"/out/$H-25-*-100-199.txt "$GF"/out/$H-25-*-300-399.txt
(cd $GF && CPUS=8-9 ./run.sh $H 25 SYNCHRONOUS 100 199 30 1 | tail -1; mv out/$H-25-SYNCHRONOUS-100-199.txt out/$H-25-SYNCHRONOUS-100-199-rm1.txt)
(cd $GF && CPUS=8-9 ./run.sh $H 25 ASYNCHRONOUS 100 199 30 1 | tail -1; mv out/$H-25-ASYNCHRONOUS-100-199.txt out/$H-25-ASYNCHRONOUS-100-199-rm1.txt)
(cd $GF && JX=-Dselfloops=0.3 CPUS=8-9 ./run.sh $H 25 SYNCHRONOUS 300 399 30 1 | tail -1; mv out/$H-25-SYNCHRONOUS-300-399.txt out/$H-25-SYNCHRONOUS-300-399-self.txt)
echo "regression set done"
"$OV/ab_within.sh" $H ASYNCHRONOUS 1 12 | tail -5
echo PV10432-DONE
