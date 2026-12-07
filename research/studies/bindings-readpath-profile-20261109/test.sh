#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/native-wheel-large-result-analysis-20261109.md.
# test.sh: the wiring check that runs BEFORE the study (queue line bindings-readpath-profile-test; the run line waits for its .done marker). No heavy run: static checks, the score.py selftest on synthetic cells,
# then run.sh in smoke mode (10,000 rows, 2 paths, 1 repetition: 13 fresh processes of a few seconds each, cores 8-11, all modes, E6 and cProfile included) and checks that every cell produced a valid result, that the
# Java GC flags and -Xms256m were accepted by the image, that the PHASE markers reached the stdout, and that score.py reads the smoke output without a void or failed cell.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
bash -n run.sh
bash -n test.sh
uv run --no-project python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' profile.py score.py
uv run --no-project --with pyflakes python -m pyflakes profile.py score.py
echo "pyflakes ok"
uv run --no-project python -I score.py --selftest
log=$HERE/smoke-run.out
RP_SMOKE=1 bash "$HERE/run.sh" > "$log" 2>&1 || { cat "$log"; echo "test.sh: the smoke run failed" >&2; exit 1; }
cat "$log"
out=$(sed -n 's/^run.sh: done .*, [0-9]* cells; table and verdict in \(.*\)\/score\.txt$/\1/p' "$log" | tail -1)
[ -n "$out" ] && [ -d "$out/cells" ] || { echo "test.sh: cannot find the smoke output directory in $log" >&2; exit 1; }
grep -q ', 13 cells;' "$log" || { echo "test.sh: expected 13 smoke cells" >&2; exit 1; }
grep -Eq '^cells ok 13, void 0, failed 0$' "$out/score.txt" || { echo "test.sh: score.py did not read 13 clean cells:" >&2; head -20 "$out/score.txt" >&2; exit 1; }
grep -q 'PHASE call=1 drain begin' "$out/cells/jgc-to_arrow-10000-r1.stdout" || { echo "test.sh: no PHASE marker in the jgc stdout" >&2; exit 1; }
grep -q 'PHASE call=1 drain begin' "$out/cells/jxms-to_arrow-10000-r1.stdout" || { echo "test.sh: no PHASE marker in the jxms stdout" >&2; exit 1; }
grep -q 'Xms256m' "$out/cells/jxms-to_arrow-10000-r1.json" || { echo "test.sh: -Xms256m is not in the jxms cell record" >&2; exit 1; }
grep -q 'PrintGC' "$out/cells/jgc-to_arrow-10000-r1.json" || { echo "test.sh: -XX:+PrintGC is not in the jgc cell record" >&2; exit 1; }
[ -s "$out/cells/cprof-to_arrow-10000-r1.json.txt" ] || { echo "test.sh: no cProfile text for to_arrow" >&2; exit 1; }
grep -q '"kind1_equal": true' "$out/cells/kind1-to_arrow-10000-r1.json" || { echo "test.sh: kind1 result differs from the unpatched one" >&2; exit 1; }
echo "test.sh ok: $out"
