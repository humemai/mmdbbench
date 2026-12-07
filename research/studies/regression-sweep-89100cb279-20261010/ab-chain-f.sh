#!/usr/bin/env bash
# Minimal repro of the Cypher cold-path signal (src/ColdIndexedCypher.java, 100k vertices, fresh JVM per sample, calls 6-20), JDK 25 and 21, 24 rounds:
# fd407f1bc0 against 89100cb279, and d665a0728d (the parent of #9601) against fe9fbc3f63 (its first commit). Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd)
export GATE_C=65
trap 'rm -f "$HOME/build-scratch/.laptop-quiet"' EXIT
touch "$HOME/build-scratch/.laptop-quiet"
for J in 25 21; do
  XMX=2g MEM=3g TMO=600 "$S/ab_run.sh" run1 coldcypher $J 24 "$S/src/ColdIndexedCypher.java"
done
OLDLIB=$HOME/build-scratch/jars-d665a0728d/arcadedb-lib NEWLIB=$HOME/build-scratch/jars-fe9fbc3f63/arcadedb-lib XMX=2g MEM=3g TMO=600 "$S/ab_run.sh" run1 coldcypher-bis-fe9fbc3f63 25 24 "$S/src/ColdIndexedCypher.java"
"$S/cleanup_sweep.sh"; echo ABCHAIN-F-DONE
