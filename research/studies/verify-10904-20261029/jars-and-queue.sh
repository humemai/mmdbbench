#!/usr/bin/env bash
# #10904 verification (lvca; fixes our #10856 fixed-width float arrays and #10847 PQ codebook kept across rebuilds): PR head 6c9e03ec73 and its parent 021c7c61ed (merge base, the control).
# CI jars for both (verify-10894's jars-ci.sh, staggered), then INSERT after the LAST line starting stale10900- of MEASURE-QUEUE.txt one comment and 8 lines (written as .new, line count asserted, then mv):
#   v10904-bytes-SHORT-jdkJ  (MEASURE 1, 3, 4, cores 4,5):  RecordBytes N=20000 DIM=1536; expect head ~6159 B/row, 9 rows/page; parent 7695 B/row, 7 rows/page
#   v10904-pq-SHORT-jdkJ     (MEASURE 1, 8, 9, cores 8-13): RebuildScaling10904 N=100000 PRODUCT PAR=6 REP=1 (correctness: kept codebook + only new vectors encoded; rebuild seconds reported, not claimed)
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; R=$B/repros; W=$R/verify-10904-20261029; J=$R/verify-10894-20261029/jars-ci.sh; Q=$B/MEASURE-QUEUE.txt
RB=$R/vector-record-bytes-20261028; RS=$R/vector-rebuild-scaling-20261028
HEAD=6c9e03ec73ee841ebe8b5fa37f9f4edce4b5c947; BASE=$(gh api repos/ArcadeData/arcadedb/commits/021c7c61ed --jq .sha)
[ ${#BASE} -eq 40 ] || { echo "no base sha"; exit 2; }
cur=$(gh pr view 10904 -R ArcadeData/arcadedb --json headRefOid --jq .headRefOid); [ "$cur" = "$HEAD" ] || echo "WARNING: PR head is now $cur; this run stays pinned at $HEAD"
HS=${HEAD:0:10}; BS=${BASE:0:10}; mkdir -p "$W/out"
timeout 4500 bash "$J" "$HS" "$HEAD" > "$W/out/jars-$HS.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$J" "$BS" "$BASE" > "$W/out/jars-$BS.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?; echo "jars $HS rc=$r1, $BS rc=$r2"
lines=()
for pair in "pr:$HS:$HEAD" "base:$BS:$BASE"; do
  IFS=: read -r kind s full <<< "$pair"; d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "$full" "$d/BUILD-INFO.txt" 2>/dev/null; then
    for jdk in 21 25; do
      name=v10904-bytes-$s-jdk$jdk; grep -q "^$name |" "$Q" || lines+=("$name | 1 | 3 | 4 | 4,5 | bash $RB/run_jdk.sh $d/arcadedb-lib $jdk $kind-$s-jdk$jdk 20000 1536 > $RB/out/$kind-$s-jdk$jdk.out 2>&1")
    done
  else echo "$kind $s: no library (see $W/out/jars-$s.out)"; fi
done
for pair in "pr:$HS:$HEAD" "base:$BS:$BASE"; do
  IFS=: read -r kind s full <<< "$pair"; d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "$full" "$d/BUILD-INFO.txt" 2>/dev/null; then
    for jdk in 21 25; do
      name=v10904-pq-$s-jdk$jdk; o=$W/out/pq-$kind-$s-jdk$jdk
      grep -q "^$name |" "$Q" || lines+=("$name | 1 | 8 | 9 | 8-13 | mkdir -p $o && JDK=$jdk JARS=$d/arcadedb-lib OUT=$o CPUS=8-13 HEAP=6g MEM=8g bash $RS/run_cell_jdk.sh 100000 PRODUCT 6 1 > $o/cell.out 2>&1")
    done
  else echo "$kind $s: no library for the pq lines"; fi
done
[ ${#lines[@]} -gt 0 ] || { echo "nothing to queue"; exit 1; }
n=$(grep -n '^stale10900-' "$Q" | tail -1 | cut -d: -f1); [ -n "$n" ] || { echo "anchor line stale10900- not found"; exit 3; }
before=$(wc -l < "$Q")
{ head -n "$n" "$Q"; echo "# P2, $(date '+%F %H:%M'): #10904 verification (lvca; fixes our #10856 fixed-width float arrays and #10847 PQ codebook kept across rebuilds): pr = head $HS, base = parent $BS (control); JDK 21 and 25; bytes N=20000 DIM=1536, pq N=100000 PRODUCT PAR=6 rep 1 (correctness, rebuild seconds not claimed); MEASURE 1"; printf '%s\n' "${lines[@]}"; tail -n +$((n + 1)) "$Q"; } > "$Q.new" \
  && [ "$(wc -l < "$Q.new")" -eq $((before + 1 + ${#lines[@]})) ] && mv "$Q.new" "$Q" && echo "inserted ${#lines[@]} line(s) after line $n"
