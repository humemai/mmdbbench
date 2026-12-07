#!/usr/bin/env bash
# REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. release.sh (NOT RUN), started by release_if_survive.sh (the release MEASURE line) only after the step-0 probe printed `VERDICT survive`. Each step chained with &&; any failure keeps the skip marker and says why:
# (1) pin.sh (the identity proof: pins equal TA-3's, wheels, PR 214 head still PR_HEAD), (2) prep.sh (own trees reproduce TA-3's tree hashes), (3) dry.sh on the REAL trees (cores 14,15, untimed), (4) dry_report.py: every one of the 6 dry runs CHECK ok, every RESULT row has its arm's cfg=, A and Z ran x/armA and B ran x/armB, the two tree hashes differ, and the dry log ends ALLDONE,
# (5) tools/release_gated.py (re-reads the dry log, runs check_timed_runners.sh) which removes repros/laptop-night-queue-20261022/skip/jvm-crossings-concurrency-ab-laptop-20261104@ab (put there by the queue line's owner).
set -u
H=$(cd "$(dirname "$0")" && pwd); S=jvm-crossings-concurrency-ab-laptop-20261104
undo() { echo "release: $1; skip marker kept"; exit 1; }
bash "$H/pin.sh" > "$H/pin-release.log" 2>&1 || undo "pin.sh failed ($(tail -n 1 "$H/pin-release.log"))"
bash "$H/prep.sh" > "$H/prep-release.log" 2>&1 || undo "prep.sh failed ($(tail -n 1 "$H/prep-release.log"))"
rm -rf "${H:?}/dry"
bash "$H/dry.sh" > "$H/dry.log" 2>&1 || undo "dry.sh failed (dry.log)"
grep -a -q '^ALLDONE' "$H/dry.log" || undo "dry.log does not end ALLDONE"
python3 -I "$H/dry_report.py" > "$H/dry-report.md.out" 2>&1 || undo "dry_report.py: $(tail -n 1 "$H/dry-report.md.out")"
[ "$(tail -n 1 "$H/dry-report.md")" = "DRY OK" ] || undo "dry-report.md does not end DRY OK"
python3 -I "$H/../../tools/release_gated.py" "$S" && echo "RELEASED $S (DRY OK)"
