#!/usr/bin/env bash
# REMOVE WHEN: PR #10432 (our #10411, and #10415/#10368/#10369 of others) is pre-verified, and after its merge verified (H=<merge sha10>).
# Head H against main ea180479d7: GavOverlayCost matrix (the #10411 shape, 2 runs per cell, cores 6-7, indicative), then the regression set
# for the view: GavTransientDeleted (#10350) wcc/scc SYNC/ASYNC 30 repeats (cores 2-3), GavAlgoFuzz seeds 100-199 SYNC and ASYNC with removals,
# and 300-399 with self-loops (cores 8-9); last, the within-run A/B compacted vs overlay on H (ab_within.sh, cores 6-7).
P=$(cd "$(dirname "$0")" && pwd); R=$P/..; H=${H:-2be2ce78d6}; RUN=$(cat ~/build-scratch/pr-10432.id)
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 30; done
d=$HOME/build-scratch/jars-$H; if [ ! -s "$d/BUILD-INFO.txt" ]; then mkdir -p "${d:?}/arcadedb-lib"; gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "${d:?}/tmp" && mv "${d:?}/tmp/BUILD-INFO.txt" "${d:?}/" && mv "${d:?}"/tmp/* "${d:?}/arcadedb-lib/" && rmdir "${d:?}/tmp"; fi; head -1 $d/BUILD-INFO.txt
OV=$R/gav-overlay-cost-20261020; GF=$R/gav-algo-fuzz-20261019
for rep in 1 2; do for M in ASYNCHRONOUS SYNCHRONOUS; do for K in 1 1000; do "$OV/run.sh" $H $M $K 6-7; done; done; done
echo "overlay matrix done"
for J in 25 21; do for Q in wcc scc; do for M in SYNCHRONOUS ASYNCHRONOUS; do (cd $GF && CPUS=2-3 zsh runG.sh $H $J GavTransientDeleted pv10432-$Q-$M "-Dpad=20000 -Dmode=$M -Dquery=$Q" 30 | tail -1 | sed "s/^/$Q $M jdk$J /"); done; done; done
(cd $GF && CPUS=8-9 ./run.sh $H 25 SYNCHRONOUS 100 199 30 1 | tail -1; mv out/$H-25-SYNCHRONOUS-100-199.txt out/$H-25-SYNCHRONOUS-100-199-rm1.txt)
(cd $GF && CPUS=8-9 ./run.sh $H 25 ASYNCHRONOUS 100 199 30 1 | tail -1; mv out/$H-25-ASYNCHRONOUS-100-199.txt out/$H-25-ASYNCHRONOUS-100-199-rm1.txt)
(cd $GF && JX=-Dselfloops=0.3 CPUS=8-9 ./run.sh $H 25 SYNCHRONOUS 300 399 30 1 | tail -1; mv out/$H-25-SYNCHRONOUS-300-399.txt out/$H-25-SYNCHRONOUS-300-399-self.txt)
echo "regression set done"
"$OV/ab_within.sh" $H ASYNCHRONOUS 1 12 | tail -5
echo PV10432-DONE
