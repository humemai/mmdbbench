#!/usr/bin/env bash
# #10894 verification (lvca's PR "Cypher CREATE VECTOR INDEX options", follow-up of Discussion #10893). PR head pinned at 1b516cd6475a0b81f0169431d1259ab3ea3893e7; control = main's SHA at launch.
# CI jars for both (staggered so each jars-ci.sh picks up its own run), then MEASURE 0 lines (JDK 21 and 25) for each SHA whose library exists, appended at the END of MEASURE-QUEUE.txt (write .new, mv).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-10894-20261029; Q=$B/MEASURE-QUEUE.txt
HEAD=1b516cd6475a0b81f0169431d1259ab3ea3893e7
cur=$(gh pr view 10894 -R ArcadeData/arcadedb --json headRefOid --jq .headRefOid)
[ "$cur" = "$HEAD" ] || echo "WARNING: PR head is now $cur; this run stays pinned at $HEAD"
MAIN=$(gh api repos/ArcadeData/arcadedb/commits/main --jq .sha)
[ ${#MAIN} -eq 40 ] || { echo "no main sha"; exit 2; }
echo "pr head $HEAD, main $MAIN"
HS=${HEAD:0:10}; MS=${MAIN:0:10}
timeout 4500 bash "$W/jars-ci.sh" "$HS" "$HEAD" > "$W/out/jars-$HS.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars-ci.sh" "$MS" "$MAIN" > "$W/out/jars-$MS.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars $HS rc=$r1, $MS rc=$r2"
lines=()
for pair in "pr:$HS:$HEAD" "main:$MS:$MAIN"; do
  IFS=: read -r kind s full <<< "$pair"
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "$full" "$d/BUILD-INFO.txt" 2>/dev/null; then
    echo "$kind $s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"
    for jdk in 21 25; do
      name=verify10894-$s-jdk$jdk
      grep -q "^$name |" "$Q" && { echo "$name already queued"; continue; }
      lines+=("$name | 0 | 2 | 3 | 4,5 | bash $W/run.sh $d/arcadedb-lib $jdk $kind-$s-jdk$jdk")
    done
  else
    echo "$kind $s: no library, nothing queued for it (see $W/out/jars-$s.out)"
  fi
done
[ ${#lines[@]} -gt 0 ] || { echo "nothing to queue"; exit 1; }
cp "$Q" "$Q.new" && { [ -z "$(tail -c1 "$Q.new")" ] || echo >> "$Q.new"; } \
  && echo "# P2, 2026-10-29: #10894 verification (lvca, Cypher CREATE VECTOR INDEX options): pr = head $HS, main = control $MS (the CHECKs for claims 1-5 are expected to fail on main); JDK 21 and 25. MEASURE 0 (correctness only). Untimed" >> "$Q.new" \
  && printf '%s\n' "${lines[@]}" >> "$Q.new" && mv "$Q.new" "$Q" && echo "appended ${#lines[@]} line(s) at the end of MEASURE-QUEUE.txt"
