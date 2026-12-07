#!/usr/bin/env bash
# run_pair.sh: the paired untimed profile in ONE tree (the fixed tree): matrix route off (label toggled) then on (label fixed), one quiet_build job each, cores 14-15. REMOVE WHEN: the fix is merged.
set -u
H=$(cd "$(dirname "$0")" && pwd)
PROF_DISABLE_MATRIX=1 "$H/run_prof_qb.sh" toggled > "$H/out/toggled.log" 2>&1; echo "toggled rc=$?"
"$H/run_prof_qb.sh" fixed > "$H/out/fixed.log" 2>&1; echo "fixed rc=$?"
echo "pair done"
