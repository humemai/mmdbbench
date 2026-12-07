#!/usr/bin/env bash
# REMOVE WHEN: the traversecost regression of mini stage qMA04 is bisected, filed and verified.
# verdict.sh PAIR JDK [OUT]: the headline figure (Cypher [*1..4] count(DISTINCT b) p50) from ab/<PAIR>-jdk<JDK>/ab-verdicts.log (or OUT).
# Prints one line and exits 0 PRESENT (CI lower bound > 1.10, >= 10 clean pairs, no collision), 10 FLAT (CI inside 0.95 to 1.05) or FASTER (CI upper bound <= 0.95), both with >= 10 clean pairs and no collision, 11 UNCLEAR (anything else: rerun, never report), 12 no data.
H=$(cd "$(dirname "$0")" && pwd); P=$1; J=$2; O=${3:-$H/ab/$P-jdk$J}; case $O in /*) ;; *) O=$H/$O;; esac; V=$O/ab-verdicts.log
[ -s "$V" ] || { echo "$P jdk$J: no data"; exit 12; }
r=$(awk '/^== /{p=($0 ~ /count\(DISTINCT b\)/ && !done)} p && /clean pairs/{c=$3; gsub(",","",c)} p && /median ratio/{r=$6; lo=$9; hi=$10; gsub(/[\[\],]/,"",lo); gsub(/[\[\],]/,"",hi); done=1}
  /^== /&&!p&&done{exit} END{if (r=="") print "none"; else print r, lo, hi, c+0}' "$V")
[ "$r" = none ] && { echo "$P jdk$J: headline figure not in $V"; exit 12; }
set -- $r; ratio=$1; lo=$2; hi=$3; clean=$4
col=$(grep -c -E 'COLLISION:|VERDICT: WEAK' "$V")
cls=11; name=UNCLEAR
if [ "$clean" -ge 10 ] && [ "$col" = 0 ]; then
  awk -v l="$lo" 'BEGIN{exit !(l>1.10)}' && { cls=0; name=PRESENT; }
  awk -v l="$lo" -v h="$hi" 'BEGIN{exit !(h<1.05 && l>0.95)}' && { cls=10; name=FLAT; }
  awk -v h="$hi" 'BEGIN{exit !(h<=0.95)}' && { cls=10; name=FASTER; }
fi
echo "$P jdk$J: ratio B/A $ratio [$lo, $hi], clean pairs $clean, collision/weak lines $col -> $name"; exit $cls
