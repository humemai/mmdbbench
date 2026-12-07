#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished. dry.sh: the UNTIMED dry run (no timed claims), started by release.sh through its MEASURE-QUEUE line (quiet_build):
#   cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, ARMS=ABZ (all three arms exercised), rounds 0..1 (both arm orders), SCALE=8 (200 timed calls per run), equal explicit 5 GiB heaps, output in dry/:
#   14 units (7 forms x 2 dims) x 3 arms x 2 rounds = 84 runs on the REAL databases and trees. Waits first until nothing is busy on the timed cores 6,7. dry_report.py (run by release.sh) writes dry-report.md.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
wheels_pinned || { echo "dry.sh: wheel pins are placeholders: stop"; echo "dry.sh finished rc=1"; exit 1; }
bash "$H/pin_sums.sh" > /dev/null || { echo "dry.sh: pin_sums.sh failed (pinned.env missing?): stop"; echo "dry.sh finished rc=1"; exit 1; }
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/find-nearest-optin-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 9000 )) NROUNDS=${NROUNDS:-1} SCALE=${SCALE:-8} EXTRA_NATIVE=${EXTRA_NATIVE:--Xmx5g} ARMS=${ARMS:-ABZ}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
OUT=$H/dry bash "$H/run_ab.sh"; rc=$?
echo "$(date +%T) run_ab.sh rc=$rc"
echo "dry.sh finished rc=$rc"; exit $rc
