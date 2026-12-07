#!/usr/bin/env bash
# REMOVE WHEN: the campaign ends. A fake study for the night queue's dry run (no timing, no ab.py): 6 rounds of two 4-second "runs" through night_take/night_gate/night_release, resumable, exit 75 at the deadline like the real studies.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/../night_lib.sh"; O=$H/out; mkdir -p "$O"
one() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.meta" ] && return 0; night_gate || return 1; sleep 4; echo "{}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1; night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  { one A $k && one B $k; } || { night_release; rm -f "$O"/[AB].$k.meta; exit 75; }
  night_release; }
for k in 0 1 2 3 4 5; do pair $k; done
echo ALLDONE
