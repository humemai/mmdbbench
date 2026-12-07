#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. release.sh: run after dry.sh ended (chained with && in the MEASURE-QUEUE line, README "Release plan"). Releases the study only when ALL hold, each gate chained with &&:
# tools/release_gated.py is happy (the dry run ended, dry_report.py exit 0 with `N of M runs CHECK ok`, N == M, check_timed_runners.sh OK) AND dry-report.md ends in DRY OK (tree B differs from tree A in both sub-studies, every arm imported arcadedb from its own tree). Only then the two skip markers (one per OUT) are removed; release_gated.py itself only knows the @ab marker, which this study does not use.
set -eu
H=$(cd "$(dirname "$0")" && pwd); S=find-nearest-native-ab-laptop-20261103; SK="$H/../laptop-night-queue-20261022/skip"
python3 -I "$H/../../tools/release_gated.py" "$S" && [ "$(tail -n 1 "$H/dry-report.md")" = "DRY OK" ] \
  && for o in ab-nd ab-lz; do rm -f "${SK:?}/$S@$o"; done && echo "RELEASED $S (@ab-nd, @ab-lz markers removed)"
