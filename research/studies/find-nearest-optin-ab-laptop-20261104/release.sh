#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python#204.
# release.sh (NOT RUN), started through a MEASURE-QUEUE line (quiet_build, cores 14,15): (1) prep.sh (wheel, overlays, trees W/A/B and their pins, libarcadedb.so, data, databases); (2) dry.sh, the untimed dry run on the REAL trees and databases (84 runs);
# (3) its gate, every part chained with &&: dry.sh ended rc 0 with ALLDONE; dry_report.py exit 0 (84 of 84 runs CHECK ok, every arm imported arcadedb from its own tree, arm B ran tree B and arms A and Z tree A, one answer DIGEST per unit across arms, the path proof lines as the README declares);
# bash tools/check_timed_runners.sh prints OK; (4) only then removes the skip marker (rm -f: a no-op when the queue keeps none for this id). Any failure keeps the marker and says why. Never edits queue files.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/$SKIP_ID
undo() { echo "release: $1; skip marker kept"; exit 1; }
bash "$H/prep.sh" > "$H/prep-dry.log" 2>&1 || undo "prep.sh failed (prep-dry.log)"
rm -rf "${H:?}/dry"
bash "$H/dry.sh" > "$H/dry.log" 2>&1 || undo "dry.sh failed (dry.log)"
grep -a -q '^ALLDONE' "$H/dry.log" || undo "dry.log does not hold ALLDONE"
python3 -I "$H/dry_report.py" > "$H/dry-report.md.out" 2>&1 || undo "dry_report.py failed (dry-report.md.out)"
[ "$(tail -n 1 "$H/dry-report.md")" = "DRY OK" ] || undo "dry-report.md does not end in DRY OK"
bash "$H/../../tools/check_timed_runners.sh" > "$H/check-timed-runners.out" 2>&1 && head -c 2 "$H/check-timed-runners.out" | grep -q '^OK' || undo "check_timed_runners.sh is not OK (check-timed-runners.out)"
rm -f "$SK" && echo "release: dry run on the real trees passed (dry-report.md), skip marker removed"
