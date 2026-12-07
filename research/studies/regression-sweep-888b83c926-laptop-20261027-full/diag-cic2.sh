#!/usr/bin/env bash
# diag-cic2.sh (2026-10-28): the exact sweep invocation of cypherindexedcount (run1.sh, default args = 1M rows) against library A, output KEPT in out-diag/cic-A.raw.
# diag-run1.sh is run1.sh with only the quiet-flag path changed (a MEASURE job holds that flag; run1.sh would wait on it forever).
set -u
H=$(cd "$(dirname "$0")" && pwd); mkdir -p "$H/out-diag"
CORES=4,5 NICE=0 XMX=2g MEM=3g TMO=600 GATE_WAIT=60 bash "$H/diag-run1.sh" "$H/../regression-sweep-66e6cadca0-20261021/src/CypherIndexedCount.java" "$HOME/build-scratch/jars-e5040d0339/arcadedb-lib" 25 "$H/out-diag/cic-A"
echo "run1 rc=$?"; head -c 600 "$H/out-diag/cic-A.txt" 2>/dev/null; echo; grep -a -E "Exception|Error|SKIPPED|run1:" "$H/out-diag/cic-A.raw" 2>/dev/null | head -8
