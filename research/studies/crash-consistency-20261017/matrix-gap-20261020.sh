#!/usr/bin/env bash
# REMOVE WHEN: the two crash gaps of 2026-10-17 are closed (read the RESULT lines). On main ea180479d7, JDK 25, cores 10-11, one container at a time:
# (a) vec with VCOMPACT=1 (a thread compacting the vector index mid-write, and once after recovery), threads 1/2/4, flush default/1, 2 runs, delete-heavy (VINS=0.4);
# (b) graph with GAV=SYNCHRONOUS (the view in synchronous mode; 2026-10-17 covered ASYNCHRONOUS only), threads 1/2/4, flush default/1, 2 runs.
S=$(cd "$(dirname "$0")" && pwd); export LIB=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib CLS=cls-vc; L=$S/out/matrix-gap-20261020.log
for fl in default 1; do for nt in 1 2 4; do for r in 1 2; do
  VCOMPACT=1 VINS=0.4 "$S/cycle.sh" vec $nt $fl 25 gap-vcompact-t$nt-f$fl-r$r 6 20 >> "$L" 2>&1
  GAV=SYNCHRONOUS "$S/cycle.sh" graph $nt $fl 25 gap-gavsync-t$nt-f$fl-r$r 6 20 >> "$L" 2>&1
done; done; done
echo "GAP-MATRIX-DONE $(date)" >> "$L"
