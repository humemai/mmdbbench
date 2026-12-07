#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/bindings-write-path-audit-20261109.md.
# test.sh: the wiring check that runs BEFORE the study (queue line bindings-ingest-profile-test; the run line waits for its .done marker). Static checks, the pure-function selfchecks, the score.py selftest,
# then run.sh in smoke mode (the 22 cells at about 10,000 rows, 1 repetition, cores 8-11) and checks that every cell produced a valid result, that the noval variants were built, that the columnar entry
# showed up where it must, and that score.py reads the smoke output without a void or failed cell.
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
uv run --no-project --offline --python 3.12 --with numpy==2.5.4 python -I profile.py --selfcheck
uv run --no-project python -I score.py --selftest > /dev/null
echo "score selftest ok"
log=$HERE/smoke-run.out
RP_SMOKE=1 bash "$HERE/run.sh" > "$log" 2>&1 || { cat "$log"; echo "test.sh: the smoke run failed" >&2; exit 1; }
cat "$log"
out=$(sed -n 's/^run.sh: done .*, [0-9]* cells; table and verdict in \(.*\)\/score\.txt$/\1/p' "$log" | tail -1)
[ -n "$out" ] && [ -d "$out/cells" ] || { echo "test.sh: cannot find the smoke output directory in $log" >&2; exit 1; }
grep -q ', 22 cells;' "$log" || { echo "test.sh: expected 22 smoke cells" >&2; exit 1; }
grep -Eq '^cells ok 22, void 0, failed 0$' "$out/score.txt" || { echo "test.sh: score.py did not read 22 clean cells:" >&2; head -30 "$out/score.txt" >&2; exit 1; }
for f in "$out"/cells/*.json; do
  grep -Eq '^ "ok": true' "$f" || { echo "test.sh: $f is not ok" >&2; exit 1; }
  grep -q '"digest": {' "$f" || { echo "test.sh: $f has no digest" >&2; exit 1; }
done
grep -q '"noval_applied": true' "$out/cells/jvm-g1-cv_noval-r1.json" || { echo "test.sh: the jvm g1 noval variant was not built" >&2; exit 1; }
grep -q '"noval_applied": true' "$out/cells/jvm-part-im_noval-r1.json" || { echo "test.sh: the jvm part noval variant was not applied" >&2; exit 1; }
grep -q 'arcadedb_n_insert_colp' "$out/cells/native-li-ic_seq-r1.json" || { echo "test.sh: native ic_seq did not use the columnar entry arcadedb_n_insert_colp" >&2; exit 1; }
grep -q 'arcadedb_n_async' "$out/cells/native-li-ic_par-r1.json" || { echo "test.sh: native ic_par did not go through the async writers" >&2; exit 1; }
grep -q 'insertColumns' "$out/cells/jvm-li-ic_par-r1.json" || { echo "test.sh: jvm ic_par did not call insertColumns through the batcher proxy" >&2; exit 1; }
grep -q 'createVerticesJson' "$out/cells/jvm-g1-cv-r1.json" || { echo "test.sh: jvm g1 did not call createVerticesJson through the proxy" >&2; exit 1; }
grep -q 'l_shipdate' "$out/cells/jvm-li-ic_par-r1.json" || { echo "test.sh: jvm ic_par has no per-column conversion record" >&2; exit 1; }
grep -q '"anon"' "$out/cells/native-part-im-r1.json" || { echo "test.sh: no cgroup memory record (anon) in the native part cell" >&2; exit 1; }
echo "test.sh ok: $out"
