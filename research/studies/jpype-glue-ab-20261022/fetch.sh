#!/usr/bin/env bash
# fetch.sh [--force]: laptop. Pulls the study's results from mini (read-only there; niced, bandwidth-limited, remote rsync pinned to CPUs 16-19) into results/ and scores them again here with the noise slice (results/ab-local.txt; mini's own ab.txt is results/ab.txt).
# Refuses until mini wrote DONE unless --force. Ratio B/A below 1 means the branch is faster; mini rows are never pooled with laptop rows.
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=ab-2610/out/jpype-glue-ab-20261022
if [ "${1:-}" != "--force" ] && ! ssh mini "test -s ~/$R/DONE"; then echo "not finished: $(ssh mini 'tail -n 3 ~/STATUS.txt | cut -c1-160')"; exit 1; fi
mkdir -p "$D/results"; nice -n 19 ionice -c3 rsync -a --bwlimit=5000 --rsync-path='nice -n 19 ionice -c3 taskset -c 16-19 rsync' "mini:$R/" "$D/results/"
python3 -I "$D/to_jsonl.py" "$D/results"; : > "$D/results/ab-local.txt"
for j in "$D"/results/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl); { echo "== $f"; python3 -I "$D/../../tools/ab.py" "$j" --noise "$D/results/noise-slice.jsonl" 2>&1; } >> "$D/results/ab-local.txt"; done
cat "$D/results/DONE"; cat "$D/results/ab-local.txt"
