#!/usr/bin/env bash
# group.sh N QUANT REPS PAR...: run_cell.sh for every PAR, REPS repetitions (rep is the OUTER loop, so a group cut short still has every config once). A cell whose log already
# holds "end rc=0" is skipped (resumable). Exit 1 if any cell failed. Env as run_cell.sh.
set -u
N=$1; Q=$2; REPS=$3; shift 3; H=$(cd "$(dirname "$0")" && pwd); OUT=${OUT:-$H/results}; bad=0
for rep in $(seq 1 "$REPS"); do for par in "$@"; do
  if grep -q 'end rc=0' "$OUT/n$N-$Q-p$par-r$rep.log" 2>/dev/null; then echo "skip n=$N $Q p$par r$rep (done)"; continue; fi
  bash "$H/run_cell.sh" "$N" "$Q" "$par" "$rep" || bad=1
done; done
exit $bad
