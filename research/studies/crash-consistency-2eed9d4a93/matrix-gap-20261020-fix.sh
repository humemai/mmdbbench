#!/usr/bin/env bash
# REMOVE WHEN: see matrix-gap-20261020.sh. Reruns the two t1-fdefault-r1 cycles that the first launch (classes not yet built) overwrote.
S=$(cd "$(dirname "$0")" && pwd); export LIB=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib CLS=cls-vc; L=$S/out/matrix-gap-20261020.log
until grep -q GAP-MATRIX-DONE "$L"; do sleep 30; done
VCOMPACT=1 VINS=0.4 "$S/cycle.sh" vec 1 default 25 gap-vcompact-t1-fdefault-r1 6 20 >> "$L" 2>&1
GAV=SYNCHRONOUS "$S/cycle.sh" graph 1 default 25 gap-gavsync-t1-fdefault-r1 6 20 >> "$L" 2>&1
echo "GAP-FIX-DONE $(date)" >> "$L"
