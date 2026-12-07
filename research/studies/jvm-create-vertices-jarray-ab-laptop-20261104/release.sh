#!/usr/bin/env bash
# REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study is finished. release.sh: run after dry.sh ended (chained with && in the MEASURE-QUEUE line, README "Queue lines"). Releases the study only when ALL hold, each gate chained with &&:
# tools/release_gated.py is happy (the dry run ended with ALLDONE in dry.log, dry_report.py exit 0 with `N of M runs CHECK ok`, N == M, check_timed_runners.sh OK) AND dry-report.md ends in DRY OK (tree A and tree B differ, every arm imported arcadedb from its own tree).
# Only then release_gated.py removes the skip marker repros/laptop-night-queue-20261022/skip/<study>@ab (put there by the queue line's owner).
set -eu
H=$(cd "$(dirname "$0")" && pwd); S=jvm-create-vertices-jarray-ab-laptop-20261104
python3 -I "$H/../../tools/release_gated.py" "$S" && [ "$(tail -n 1 "$H/dry-report.md")" = "DRY OK" ] && echo "RELEASED $S (DRY OK)"
