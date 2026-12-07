#!/usr/bin/env bash
# #10900 verification (lvca: a retired LSMVectorIndex throws, fixes our #10897): StaleIndex.java on the PR head 0563ad0324 and on its parent, main 7cae3b124a
# (the control: there the old bucket object answers 0). CI jars for both (verify-10894's jars-ci.sh, staggered), then MEASURE 0 lines for JDK 21 and 25,
# INSERTED after the last diag-cic-round0 line (P2 evidence goes before the P3/P4 lines), written as .new then mv.
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/vector-stale-index-20261029; J=$B/repros/verify-10894-20261029/jars-ci.sh; Q=$B/MEASURE-QUEUE.txt
HEAD=0563ad03242be7f6cc61674358c0852b17bc18d6; BASE=$(gh api repos/ArcadeData/arcadedb/commits/7cae3b124a --jq .sha)
[ ${#BASE} -eq 40 ] || { echo "no base sha"; exit 2; }
cur=$(gh pr view 10900 -R ArcadeData/arcadedb --json headRefOid --jq .headRefOid); [ "$cur" = "$HEAD" ] || echo "WARNING: PR head is now $cur; this run stays pinned at $HEAD"
HS=${HEAD:0:10}; BS=${BASE:0:10}; mkdir -p "$W/out"
timeout 4500 bash "$J" "$HS" "$HEAD" > "$W/out/jars-$HS.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$J" "$BS" "$BASE" > "$W/out/jars-$BS.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?; echo "jars $HS rc=$r1, $BS rc=$r2"
lines=()
for pair in "pr:$HS:$HEAD" "base:$BS:$BASE"; do
  IFS=: read -r kind s full <<< "$pair"; d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "$full" "$d/BUILD-INFO.txt" 2>/dev/null; then
    for jdk in 21 25; do name=stale10900-$s-jdk$jdk; grep -q "^$name |" "$Q" && continue; lines+=("$name | 0 | 2 | 3 | 4,5 | bash $W/run.sh $d/arcadedb-lib $jdk $kind-$s-jdk$jdk"); done
  else echo "$kind $s: no library (see $W/out/jars-$s.out)"; fi
done
[ ${#lines[@]} -gt 0 ] || { echo "nothing to queue"; exit 1; }
n=$(grep -n '^diag-cic-round0 |' "$Q" | tail -1 | cut -d: -f1); [ -n "$n" ] || { echo "anchor line diag-cic-round0 not found"; exit 3; }
before=$(wc -l < "$Q")
{ head -n "$n" "$Q"; echo "# P2, $(date '+%F %H:%M'): #10900 verification (lvca, a retired LSMVectorIndex throws; fixes our #10897): pr = head $HS, base = parent $BS (control); JDK 21 and 25; MEASURE 0"; printf '%s\n' "${lines[@]}"; tail -n +$((n + 1)) "$Q"; } > "$Q.new" \
  && [ "$(wc -l < "$Q.new")" -eq $((before + 1 + ${#lines[@]})) ] && mv "$Q.new" "$Q" && echo "inserted ${#lines[@]} line(s) after line $n"
