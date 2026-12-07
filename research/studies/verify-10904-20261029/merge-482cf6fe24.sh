#!/usr/bin/env bash
# #10904 merged as 482cf6fe24 (head b071ecba4b): verify #10856 and #10847 on the MERGE commit, both JDKs (the watcher's standard).
# CI jars for the merge, then in MEASURE-QUEUE.txt: insert v10904-bytes-merge-482cf6fe24-jdk21/25 before the first v10904-pq- line, and
# rename the two not-yet-started v10904-pq-b071ecba4b-* lines to the merge (.new, line count asserted, mv). The base 021c7c61ed lines stay.
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; R=$B/repros; W=$R/verify-10904-20261029; Q=$B/MEASURE-QUEUE.txt; M=$HOME/build-scratch/measure-queue
RB=$R/vector-record-bytes-20261028; OLD=b071ecba4b
FULL=$(gh api repos/ArcadeData/arcadedb/commits/482cf6fe24 --jq .sha); S=${FULL:0:10}; [ ${#FULL} -eq 40 ] || { echo "no sha"; exit 2; }
timeout 4500 bash "$R/verify-10894-20261029/jars-ci.sh" "$S" "$FULL" > "$W/out/jars-$S.out" 2>&1; rc=$?; echo "jars $S rc=$rc"
d=$HOME/build-scratch/jars-$S; [ $rc = 0 ] && grep -q "$FULL" "$d/BUILD-INFO.txt" || { echo "no library for $S"; exit 1; }
for n in v10904-pq-$OLD-jdk21 v10904-pq-$OLD-jdk25; do [ -e "$M/$n.log" ] && { echo "$n already started: left as is"; exit 3; }; done
before=$(wc -l < "$Q"); first=$(grep -n '^v10904-pq-' "$Q" | head -1 | cut -d: -f1); [ -n "$first" ] || { echo "no v10904-pq- line"; exit 4; }
{ head -n $((first - 1)) "$Q"
  echo "# P2, $(date '+%F %H:%M'): #10904 merged as $S (head $OLD): #10856 bytes and #10847 PQ verified on the merge commit; the pq lines below were renamed from $OLD"
  for jdk in 21 25; do echo "v10904-bytes-merge-$S-jdk$jdk | 1 | 3 | 4 | 4,5 | bash $RB/run_jdk.sh $d/arcadedb-lib $jdk merge-$S-jdk$jdk 20000 1536 > $RB/out/merge-$S-jdk$jdk.out 2>&1"; done
  tail -n +"$first" "$Q" | sed -E "/^v10904-pq-$OLD-/ { s/v10904-pq-$OLD-/v10904-pq-merge-$S-/; s/jars-$OLD/jars-$S/g; s/pq-pr-$OLD-/pq-merge-$S-/g; }"; } > "$Q.new" \
  && [ "$(wc -l < "$Q.new")" -eq $((before + 3)) ] && [ "$(grep -c "^v10904-pq-merge-$S-" "$Q.new")" -eq 2 ] && [ "$(grep -c "^v10904-pq-$OLD-" "$Q.new")" -eq 0 ] \
  && mv "$Q.new" "$Q" && echo "queued merge lines" && grep -n "v10904-.*$S\|#10904 merged" "$Q" | cut -c1-150
