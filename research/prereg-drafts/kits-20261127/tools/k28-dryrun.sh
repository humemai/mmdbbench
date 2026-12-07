#!/usr/bin/env bash
# k28-dryrun.sh KITDIR PREFIX FAULT OUT [EXPECTED_RC]: a stand-in dry run of a kit in a scratch output root; prints the exit code and the end of
# the analysis. PREFIX is INS or MP. With a fault of "none" no fault is injected.
set -euo pipefail
kit="$1"
prefix="$2"
fault="$3"
out="$4"
want="${5:-0}"
here="$(cd "$(dirname "$0")" && pwd)"
root="$(mktemp -d "$here/dry-XXXXXX")"
[ "$fault" = none ] && fault=""
rc=0
env "${prefix}_DRYRUN=1" "${prefix}_DRY_FAULT=$fault" "${prefix}_OUT_ROOT=$root" OUT="$out" bash "$kit/run_ab.sh" >"$root/night.log" 2>&1 || rc=$?
echo "kit=$(basename "$kit") out=$out fault=${fault:-none} rc=$rc expected=$want runs=$(ls "$root/$out/runs" 2>/dev/null | grep -c 'meta.json' || true) root=$root"
if [ -f "$root/$out/analysis.txt" ]; then
    grep -E '^(VALIDITY|DECISION|THIS IS|STOPPED|timed runs)|VALIDITY:' "$root/$out/analysis.txt" | cut -c1-300
else
    tail -n 20 "$root/night.log"
fi
[ "$rc" = "$want" ]
