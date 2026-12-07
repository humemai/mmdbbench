#!/usr/bin/env bash
# REMOVE WHEN: the 26.11.1 pre-release regression checks (README.md here) are read.
# E-08 / #9241 regression check (fixed by #9252 in 26.10.1): a vector search during COMPACT INDEX must find every record added since the last graph build.
# The repro filed in #9241 (Repro08VectorSearchDuringCompaction: 50,000 x 32-dim COSINE LSM_VECTOR, 500 more inserted, COMPACT INDEX on a second thread while the first
# searches; modes insert and delete). One run takes about 2 to 3 minutes. Verdict words: REPRODUCED = REGRESSED, NOT-REPRODUCED = FIX-HOLDS.
# Expected: both jar sets NOT-REPRODUCED (26.10.2 contains the fix; the positive control would be 1addb51950, whose jars are no longer on disk).
# Usage: bash run_e08.sh      (env: MODES="insert delete" N=50000 M=500; see lib.sh)
. "$(dirname "$0")/lib.sh"
MODES=${MODES:-"insert delete"}; N=${N:-50000}; M=${M:-500}
mkdir -p "$OUT"; : > "$OUT/E08-summary.txt"
rc=0
for set in $SETS; do for jdk in $JDKS; do for mode in $MODES; do
  rc_one E08 Repro08VectorSearchDuringCompaction "$set" "$jdk" 3g 4 "$mode" @DB@ "$mode" "$N" "$M" || rc=1
done; done; done
echo "---- E-08 summary (REPRODUCED = REGRESSED, NOT-REPRODUCED = FIX-HOLDS) ----"; cat "$OUT/E08-summary.txt"
exit $rc
