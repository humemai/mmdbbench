#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its N per path and wheel is quoted in arcadedb-python#336.
# test.sh: the wiring check that runs BEFORE the study (queue line ingest-integrity-stress-test; the run line waits for its .done marker). Static checks, the pure-function selfchecks, the score.py selftest,
# then run.sh in smoke mode (1 process of 2 cycles per path and arm, both released wheels, cores 8-11) and checks that every cycle wrote a result line, that no cycle is a harness failure,
# and prints the ESTIMATE of the study from the smoke means. A cycle that is silent or raised in the smoke is NOT a test failure here: it is a finding, read in score.txt.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
bash -n run.sh
bash -n test.sh
uv run --no-project python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' stress.py score.py
uv run --no-project --with pyflakes python -m pyflakes stress.py score.py
echo "pyflakes ok"
uv run --no-project python -I stress.py --selfcheck
uv run --no-project python -I score.py --selftest
log=$HERE/smoke-run.out
IS_SMOKE=1 bash "$HERE/run.sh" > "$log" 2>&1 || { cat "$log"; echo "test.sh: the smoke run failed" >&2; exit 1; }
cat "$log"
out=$(sed -n 's/^run.sh: done .*, [0-9]* cycles; table and verdict in \(.*\)\/score\.txt$/\1/p' "$log" | tail -1)
[ -n "$out" ] && [ -d "$out/cells" ] || { echo "test.sh: cannot find the smoke output directory in $log" >&2; exit 1; }
# arms: the two released wheels, plus one per candidate tree variable that is set (2026-11-10: the candidate run has 4 arms, 14 paths x 4 arms x 2 cycles = 112)
NARMS=2; [ -z "${IS_CAND_TREE_N:-}" ] || NARMS=$((NARMS + 1)); [ -z "${IS_CAND_TREE_J:-}" ] || NARMS=$((NARMS + 1))
WANT=$((14 * NARMS * 2))
grep -q ", $WANT cycles;" "$log" || { echo "test.sh: expected $WANT smoke cycles (14 paths x $NARMS arms x 2)" >&2; exit 1; }
if grep -h '"class": "harness"' "$out"/cells/*.jsonl > /dev/null; then echo "test.sh: a smoke cycle failed in the harness itself:" >&2; grep -h '"class": "harness"' "$out"/cells/*.jsonl | head -5 >&2; exit 1; fi
cat "$out/estimate.txt"
echo "test.sh ok: $out"
