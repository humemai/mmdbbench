#!/usr/bin/env bash
# retarget.sh OLD10 NEW: move the #10920 head lines (lsmchurn-10920-OLD-jdk*) to a newer PR head after a STALE pin event:
# CI jars for NEW, rewrite the not-yet-run lines (new names, so the old .stale markers do not apply), write PINS for NEW,
# then remove the old lines' .stale markers and the old jars dir. Line count asserted, .new + mv.
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; R=$B/repros; W=$R/verify-10920-20261029; Q=$B/MEASURE-QUEUE.txt; M=$HOME/build-scratch/measure-queue
OLD=$1; FULL=$(gh api repos/ArcadeData/arcadedb/commits/$2 --jq .sha); NEW=${FULL:0:10}; [ ${#FULL} -eq 40 ] || { echo "no sha"; exit 2; }
timeout 4500 bash "$R/verify-10894-20261029/jars-ci.sh" "$NEW" "$FULL" > "$W/out/jars-$NEW.out" 2>&1; rc=$?; echo "jars $NEW rc=$rc"
grep -q "$FULL" "$HOME/build-scratch/jars-$NEW/BUILD-INFO.txt" 2>/dev/null || { echo "no library for $NEW"; exit 1; }
for n in lsmchurn-10920-$OLD-jdk21 lsmchurn-10920-$OLD-jdk25; do [ -e "$M/$n.log" ] && { echo "$n already started: left as is"; exit 3; }; done
cnt=$(grep -c "^lsmchurn-10920-$OLD-" "$Q"); [ "$cnt" -eq 2 ] || { echo "expected 2 lines for $OLD, found $cnt"; exit 4; }
before=$(wc -l < "$Q")
sed -E "/^lsmchurn-10920-$OLD-/ s/$OLD/$NEW/g; /^# P2, .*#10920 verification/ s/head $OLD/head $NEW (retargeted from $OLD after a STALE pin event)/" "$Q" > "$Q.new" \
  && [ "$(wc -l < "$Q.new")" -eq "$before" ] && [ "$(grep -c "^lsmchurn-10920-$NEW-" "$Q.new")" -eq 2 ] \
  && printf '%s\n' "pr ArcadeData/arcadedb#10920 open $FULL" "path $HOME/build-scratch/jars-$NEW/arcadedb-lib" "checked $(date +%F)" > "$W/PINS.new" \
  && mv "$Q.new" "$Q" && mv "$W/PINS.new" "$W/PINS" && echo "retargeted to $NEW" \
  && rm -f "$M/lsmchurn-10920-$OLD-jdk21.stale" "$M/lsmchurn-10920-$OLD-jdk25.stale" \
  && [ "$(grep -c "jars-$OLD" "$Q")" -eq 0 ] && rm -rf "$HOME/build-scratch/jars-$OLD" && echo "removed old markers and jars-$OLD" \
  && python3 -I "$B/tools/pin_check.py" "$W/PINS"
