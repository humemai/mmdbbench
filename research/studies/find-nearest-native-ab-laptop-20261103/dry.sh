#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. dry.sh: the UNTIMED dry run (no timed claims), both sub-studies one after the other (dry-nd, then dry-lz):
#   ./dry.sh > dry.log 2>&1        (the MEASURE-QUEUE line of README "Release plan" runs it on cores 14,15 and then release.sh)
# Needs the main wheel pinned (pin_wheels.sh: wheel, trees, overlays), data.sha256 and db.pins. Refuses while a pin is a placeholder. prep.sh (run by run_ab.sh) proves one libarcadedb.so in every tree. Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down),
# a throwaway lock, ARMS=ABZ (all three arms exercised), rounds 0..1 (both arm orders), SCALE=8 (200 timed calls per run), equal explicit 5 GiB heaps, output in dry-nd/ and dry-lz/: nd 10 units + lz 8 units, x 3 arms x 2 rounds = 108 runs
# on the REAL databases and wheels. Waits first until nothing is busy on the timed cores 6,7. Then dry_report.py writes dry-report.md (tree B differs from tree A; every arm imported arcadedb from its own tree).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
wheels_pinned || { echo "dry.sh: wheel pins are placeholders: stop"; echo "dry.sh finished rc=1"; exit 1; }
bash "$H/pin_sums.sh" > /dev/null || { echo "dry.sh: pin_sums.sh failed (pinned.env missing?): stop"; echo "dry.sh finished rc=1"; exit 1; }
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/find-nearest-native-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 9000 )) NROUNDS=${NROUNDS:-1} SCALE=${SCALE:-8} EXTRA_NATIVE=${EXTRA_NATIVE:--Xmx5g} ARMS=${ARMS:-ABZ}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
RC=0
for s in nd lz; do
  OUT=$H/dry-$s STUDY= bash "$H/run_ab.sh"; rc=$?; echo "$(date +%T) run_ab.sh $s rc=$rc"; [ $rc = 0 ] || RC=$rc
done
python3 -I "$H/dry_report.py" > "$H/dry-report.md.out" 2>&1; rr=$?; tail -3 "$H/dry-report.md.out"; [ $rr = 0 ] || RC=$rr
echo "dry.sh finished rc=$RC"; exit $RC
