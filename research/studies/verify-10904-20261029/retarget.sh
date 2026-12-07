#!/usr/bin/env bash
# retarget.sh OLD10 NEW10: retarget the #10904 pr lines (v10904-*-OLD-*) of MEASURE-QUEUE.txt to a newer PR head (first use 6c9e03ec73 -> 6f0c711d4f, lvca's review follow-up).
# CI jars via verify-10894's jars-ci.sh, then each not-yet-started
# v10904-*-6c9e03ec73-* line of MEASURE-QUEUE.txt is rewritten in place (.new, line count asserted, mv). The base 021c7c61ed lines stay.
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; R=$B/repros; W=$R/verify-10904-20261029; Q=$B/MEASURE-QUEUE.txt; M=$HOME/build-scratch/measure-queue
OLD=$1; NEWFULL=$(gh api repos/ArcadeData/arcadedb/commits/$2 --jq .sha); NEW=${NEWFULL:0:10}
[ ${#NEWFULL} -eq 40 ] || { echo "no sha"; exit 2; }
timeout 4500 bash "$R/verify-10894-20261029/jars-ci.sh" "$NEW" "$NEWFULL" > "$W/out/jars-$NEW.out" 2>&1; rc=$?
echo "jars $NEW rc=$rc"
[ $rc = 0 ] && grep -q "$NEWFULL" "$HOME/build-scratch/jars-$NEW/BUILD-INFO.txt" || { echo "no library for $NEW"; exit 1; }
started=(); for n in $(grep -oE "^v10904-[a-z]+-$OLD-jdk[0-9]+" "$Q"); do [ -e "$M/$n.log" ] && started+=("$n"); done
[ ${#started[@]} -eq 0 ] || { echo "already started, left as is: ${started[*]}"; exit 3; }
cnt=$(grep -c "^v10904-[a-z]*-$OLD-" "$Q"); [ "$cnt" -eq 4 ] || { echo "expected 4 lines for $OLD, found $cnt"; exit 4; }
before=$(wc -l < "$Q")
sed -E "/^v10904-[a-z]+-$OLD-/ s/$OLD/$NEW/g; /^# P2, .*#10904 verification/ s/pr = head [0-9a-f]{10}( \(retargeted[^)]*\))?/pr = head $NEW (retargeted from $OLD to the PR head of $(date +%H:%M))/" "$Q" > "$Q.new" \
  && [ "$(wc -l < "$Q.new")" -eq "$before" ] && [ "$(grep -c "^v10904-[a-z]*-$NEW-" "$Q.new")" -eq 4 ] && [ "$(grep -c "$OLD" "$Q.new")" -eq 1 ] \
  && mv "$Q.new" "$Q" && echo "retargeted 4 lines to $NEW" && grep -n "v10904\|#10904 verification" "$Q" | cut -c1-140
