#!/usr/bin/env bash
# REMOVE WHEN: #10267 has its clean A/B numbers posted. Waits for the regression sweep to end, then the two clean A/Bs, then ab.py on each.
cd "$(dirname "$0")"
while pgrep -f "[r]erun.sh e5040d0339 cdaade99c1" > /dev/null; do sleep 120; done
./ab_build.sh default-vs-sorted DEFAULT SORTED 9
./ab_build.sh default-vs-sorted-nospill DEFAULT SORTED_P1_M4 9
for n in default-vs-sorted default-vs-sorted-nospill; do echo "== $n"; python3 -I ../../tools/ab.py ab/$n.jsonl --noise "$HOME/build-scratch/laptop_noise.jsonl"; done
echo AB-CHAIN-DONE
