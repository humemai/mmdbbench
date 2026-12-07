#!/usr/bin/env bash
# REMOVE WHEN: the mini lane study of this folder is finished and its result is in the report. Run on the LAPTOP: fetch.sh [--force]. Pulls ~/ab-2610/out/<study>/ from mini (read-only, small files, niced) into ./results and re-scores it with this laptop's tools/ab.py --noise
# on the noise slice taken from mini (to_jsonl.py + score.py). Refuses until mini wrote DONE or NOSTART (--force: partial results). Mini rows are never pooled with laptop rows. Output: results/summary.txt (+ ab.txt, abC.txt, abI.txt).
set -eu
D=$(cd "$(dirname "$0")" && pwd); STUDY=$(basename "$D"); R=ab-2610/out/$STUDY
if [ "${1:-}" != "--force" ] && ! ssh mini "test -s ~/$R/DONE -o -s ~/$R/NOSTART"; then
  echo "not finished: $(ssh mini "tail -n 3 ~/$R/driver.log 2>/dev/null | cut -c1-200")"; exit 1; fi
mkdir -p "$D/results"; nice -n 19 rsync -a --bwlimit=5000 "mini:$R/" "$D/results/"
for m in NOSTART DONE; do [ -s "$D/results/$m" ] && { echo "== $m"; cat "$D/results/$m"; }; done
[ -s "$D/results/NOSTART" ] && exit 0
python3 -I "$D/to_jsonl.py" "$D/results"; python3 -I "$D/score.py" "$D/results" --noise "$D/results/noise-slice.jsonl"
cat "$D/results/summary.txt"; echo "arms: $D/results/arms.txt   C heap: $(cat "$D/results/c_xmx_mb" 2>/dev/null || echo none) MiB"
