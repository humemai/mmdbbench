#!/usr/bin/env bash
# REMOVE WHEN: the mini lanes A/A result is read. Run on the laptop: pulls the results (read-only on mini, a few hundred small files) and scores them.
# fetch.sh [--force]: without --force it refuses until mini has written DONE. Output: results/ here, score.txt and score.json inside it.
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=ab-2610/out/mini-lanes-aa-20261022
if [ "${1:-}" != "--force" ] && ! ssh mini "test -s ~/$R/DONE"; then
  echo "not finished: $(ssh mini 'tail -n 3 ~/STATUS.txt | cut -c1-160; tail -n 2 ~/'$R'/driver.log 2>/dev/null')"; exit 1
fi
mkdir -p "$D/results"
rsync -a "mini:$R/" "$D/results/"
python3 -I "$D/score.py" "$D/results" --ab "$D/../../tools/ab.py" --noise "$D/results/noise-slice.jsonl"
