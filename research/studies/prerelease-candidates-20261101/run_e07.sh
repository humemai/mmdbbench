#!/usr/bin/env bash
# REMOVE WHEN: the 26.11.1 pre-release regression checks (README.md here) are read.
# E-07 / #10712 regression check (count(*) and countType() at REPEATABLE_READ; reported in our comment of 2026-10-25, fixed by #10793, verified on d37fed8ee2).
# Expected: 26.10.2 REPRODUCED (positive control), main 4971f09ce2 NOT-REPRODUCED. A line per jar set and JDK; exit 0 when every cell has a verdict.
# Usage: bash run_e07.sh
. "$(dirname "$0")/lib.sh"
mkdir -p "$OUT"; : > "$OUT/E07-summary.txt"
rc=0
for set in $SETS; do for jdk in $JDKS; do
  rc_one E07 Repro07RrCount "$set" "$jdk" 512m 2 rr-count @DB@ || rc=1
done; done
echo "---- E-07 summary ----"; cat "$OUT/E07-summary.txt"
exit $rc
