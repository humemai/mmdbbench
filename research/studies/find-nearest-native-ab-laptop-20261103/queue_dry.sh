#!/usr/bin/env bash
# queue_dry.sh (2026-11-04): MEASURE-QUEUE wrapper (a queue command may not contain '|' or '||'): the dry run (dry.sh), then score.py on the
# two dry outputs as a check of the scorer after its 2026-11-04 edits (the dry has too few rounds for a verdict; a WEAK/INVALID line is expected,
# a Python traceback is not), then release.sh, which removes the skip markers only after DRY OK. A scorer traceback stops before the release.
set -u
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 2
./dry.sh > dry.log 2>&1; rc=$?
[ "$rc" = 0 ] || { echo "dry.sh rc=$rc (dry.log)"; exit "$rc"; }
for s in nd lz; do
  python3 -I score.py "$H/dry-$s" > "dry-$s.score.out" 2>&1; echo "score.py dry-$s rc=$?" >> dry-score.rc
  if grep -q 'Traceback' "dry-$s.score.out"; then echo "score.py crashed on dry-$s (dry-$s.score.out): not releasing"; exit 3; fi
done
./release.sh
