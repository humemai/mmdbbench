#!/usr/bin/env bash
# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
cd "$(dirname "$0")"
P=$HOME/build-scratch/gap-triage-20261013/patch-gavfilter
for jdk in 25 21; do
  MEM=2g XMX=1536m ./run.sh 10-11 19 $jdk out/repro-main-$jdk GavTriangleFilter -- @DB@ 10000 180000 5
  PATCH=$P MEM=2g XMX=1536m ./run.sh 10-11 19 $jdk out/repro-patch-$jdk GavTriangleFilter -- @DB@ 10000 180000 5
done
