#!/usr/bin/env bash
# REMOVE WHEN: the mini lane study of this folder is finished and its result is in the report. Run on the laptop: mini_fetch.sh [--force]. Pulls ~/ab-2610/out/<study>/ from mini (read-only, small files)
# into ./mini-results and scores it with the laptop's tools/ab.py --noise on the noise slice taken from mini. Refuses until mini wrote DONE or NOSTART (--force: partial results). Output: mini-results/ab.txt.
set -eu
D=$(cd "$(dirname "$0")" && pwd); STUDY=$(basename "$D"); R=ab-2610/out/$STUDY
if [ "${1:-}" != "--force" ] && ! ssh mini "test -s ~/$R/DONE -o -s ~/$R/NOSTART"; then
  echo "not finished: $(ssh mini "tail -n 3 ~/$R/driver.log 2>/dev/null | cut -c1-200")"; exit 1; fi
mkdir -p "$D/mini-results"; rsync -a "mini:$R/" "$D/mini-results/"
for m in NOSTART DONE; do [ -s "$D/mini-results/$m" ] && { echo "== $m"; cat "$D/mini-results/$m"; }; done
[ -s "$D/mini-results/NOSTART" ] && exit 0
python3 -I "$D/to_jsonl.py" "$D/mini-results"; : > "$D/mini-results/ab.txt"
for j in "$D"/mini-results/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
  { echo "== $f"; python3 -I "$D/../../tools/ab.py" "$j" --noise "$D/mini-results/noise-slice.jsonl" 2>&1; } >> "$D/mini-results/ab.txt"; done
grep -E "^==|clean pairs|VERDICT|median" "$D/mini-results/ab.txt"
