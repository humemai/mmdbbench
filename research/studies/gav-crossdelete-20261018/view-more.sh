#!/usr/bin/env bash
# REMOVE WHEN: the #10303 view question is answered. 60 more seeds per view mode on the PR head and on main (cores 8-11, one at a time):
# does the view miss an edge (view edges < E records) while the edge lists are clean, on the head only?
cd "$(dirname "$0")"
for S in 95fb7a8079 cdaade99c1; do for M in SYNCHRONOUS ASYNCHRONOUS; do ./run.sh $S 25 $M 31 90; done; done
for f in out/*-25-*SYNCHRONOUS-31-90-v40-u1.txt; do echo "$f: view<records $(grep -a ' view | ' $f | awk '{for(i=1;i<=NF;i++) if($i=="edges"){e=$(i+1); r=$(i+3); gsub(/[()]/,"",r); if (e+0 < r+0) c++}} END{print c+0}') of $(grep -ac ' view | ' $f), adjacency problems $(grep -ac 'problems [1-9]' $f)"; done
echo VIEW-MORE-DONE
