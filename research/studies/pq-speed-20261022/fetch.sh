#!/usr/bin/env bash
# fetch.sh in|out [--force]: laptop. Pulls one PQ job's results from mini (read-only there; niced, bandwidth-limited, remote rsync pinned to CPUs 16-19) into results-in/ or results-out/ and scores them there (score.txt, score.json).
# Refuses until mini wrote the job's DONE unless --force. The mini-side score is results-*/score-on-mini.txt. (The OUT job also has captune.txt, caps.env; both jobs have fused-gate.txt.)
set -eu
D=$(cd "$(dirname "$0")" && pwd); J=${1:?usage: fetch.sh in|out [--force]}; R=ab-2610/out/pq-speed-$J-20261022
if [ "${2:-}" != "--force" ] && ! ssh mini "test -s ~/$R/DONE"; then echo "not finished: $(ssh mini 'tail -n 3 ~/STATUS.txt | cut -c1-160')"; exit 1; fi
mkdir -p "$D/results-$J"; nice -n 19 ionice -c3 rsync -a --bwlimit=5000 --rsync-path='nice -n 19 ionice -c3 taskset -c 16-19 rsync' "mini:$R/" "$D/results-$J/"
python3 -I "$D/score.py" "$D/results-$J" --ab "$D/../../tools/ab.py" --noise "$D/results-$J/noise-slice.jsonl"
