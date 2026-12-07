#!/usr/bin/env bash
# #10920 verification (lvca; fixes our #10919: a full LSM compaction once range scans paid for the dead entries): LsmChurnSeries 6000 rounds,
# default settings, on the PR head 2d37bd8c35 (JDK 21 and 25) and on its merge base 5d0b528c2d (JDK 25, control). CI jars for both, then
# MEASURE 0 lines before the first v10904-pq- line of MEASURE-QUEUE.txt (.new, count asserted, mv). The head lines carry pins= (PR open at this head).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; R=$B/repros; W=$R/verify-10920-20261029; J=$R/verify-10894-20261029/jars-ci.sh; Q=$B/MEASURE-QUEUE.txt
L=$R/lsm-churn-growth-20261029; HEAD=2d37bd8c356229a42080b4d125c5cb73b2ff6f95; BASE=5d0b528c2d8b57a2bb7365c25daa4044e14bfbd2; HS=${HEAD:0:10}; BS=${BASE:0:10}; mkdir -p "$W/out"
timeout 4500 bash "$J" "$HS" "$HEAD" > "$W/out/jars-$HS.out" 2>&1 & p1=$!
sleep 120
timeout 4500 bash "$J" "$BS" "$BASE" > "$W/out/jars-$BS.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?; echo "jars $HS rc=$r1, $BS rc=$r2"
for s in "$HS:$HEAD" "$BS:$BASE"; do d=$HOME/build-scratch/jars-${s%%:*}; grep -q "${s#*:}" "$d/BUILD-INFO.txt" 2>/dev/null || { echo "no library for ${s%%:*}"; exit 1; }; done
printf '%s\n' "pr ArcadeData/arcadedb#10920 open $HEAD" "path $HOME/build-scratch/jars-$HS/arcadedb-lib" "checked $(date +%F)" > "$W/PINS"
first=$(grep -n '^v10904-pq-' "$Q" | head -1 | cut -d: -f1); [ -n "$first" ] || { echo "no anchor"; exit 3; }; before=$(wc -l < "$Q")
{ head -n $((first - 1)) "$Q"
  echo "# P2, $(date '+%F %H:%M'): #10920 verification (lvca's fix of our #10919, cost-based full LSM compaction): LsmChurnSeries 6000 rounds, default settings; head $HS JDK 21+25 (pins=), merge base $BS JDK 25 (control); sizes and deadEntriesSkipped are the claim (MEASURE 0)"
  for jdk in 21 25; do echo "lsmchurn-10920-$HS-jdk$jdk | 0 | 2 | 3 | 4,5 | CLS=LsmChurnSeries bash $L/run.sh $HOME/build-scratch/jars-$HS/arcadedb-lib $jdk pr10920-$HS-jdk$jdk 6000 250 | pins=$W/PINS"; done
  echo "lsmchurn-10920-$BS-jdk25 | 0 | 2 | 3 | 4,5 | CLS=LsmChurnSeries bash $L/run.sh $HOME/build-scratch/jars-$BS/arcadedb-lib 25 base10920-$BS-jdk25 6000 250"
  tail -n +"$first" "$Q"; } > "$Q.new" && [ "$(wc -l < "$Q.new")" -eq $((before + 4)) ] && mv "$Q.new" "$Q" && echo "queued 3 lines before line $first"
