#!/usr/bin/env bash
# REMOVE WHEN: the 26.11.1 pre-release regression checks (README.md here) are read.
# E-06 / #10507 regression check (fixed by #10508 and #10572 in 26.11.1): a READ_ONLY close() must not rewrite statistics.json / last-tx-id.bin.
# Repro06ReadOnlyClose: write N, read-only open (kept), a second process adds M and closes, the read-only process closes LAST; then count(*) vs scan vs CHECK DATABASE.
# Expected: 26.10.2 REPRODUCED (the positive control: the bug is in that release), main 4971f09ce2 NOT-REPRODUCED. A line per jar set and JDK; exit 0 when every cell has a verdict.
# Usage: bash run_e06.sh      (env: see lib.sh; N=1000 M=500)
. "$(dirname "$0")/lib.sh"
N=${N:-1000}; M=${M:-500}
: > "$OUT/E06-summary.txt" 2> /dev/null || { mkdir -p "$OUT" && : > "$OUT/E06-summary.txt"; }
rc=0
for set in $SETS; do for jdk in $JDKS; do
  rc_one E06 Repro06ReadOnlyClose "$set" "$jdk" 256m 2 ro-close orch @DB@ "$N" "$M" || rc=1
done; done
echo "---- E-06 summary ----"; cat "$OUT/E06-summary.txt"
exit $rc
