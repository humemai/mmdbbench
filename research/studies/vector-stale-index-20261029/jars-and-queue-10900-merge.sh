#!/usr/bin/env bash
# #10897 verification on the merge commit of #10900 (65b0ad7d33, squash; parent 7cae3b124a = the control already queued as stale10900-7cae3b124a-*):
# CI jars, then MEASURE 0 lines for JDK 21 and 25 inserted after the last stale10900 line (.new then mv, line count asserted).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/vector-stale-index-20261029; J=$B/repros/verify-10894-20261029/jars-ci.sh; Q=$B/MEASURE-QUEUE.txt
M=65b0ad7d33679fc7148e7724d4dfc5aa7b8f1124; MS=${M:0:10}; d=$HOME/build-scratch/jars-$MS
timeout 4500 bash "$J" "$MS" "$M" > "$W/out/jars-$MS.out" 2>&1; echo "jars $MS rc=$?"
[ -d "$d/arcadedb-lib" ] && grep -q "$M" "$d/BUILD-INFO.txt" 2>/dev/null || { echo "no library for $MS"; exit 1; }
n=$(grep -n '^stale10900-' "$Q" | tail -1 | cut -d: -f1); [ -n "$n" ] || { echo "anchor stale10900 not found"; exit 3; }
before=$(wc -l < "$Q")
{ head -n "$n" "$Q"; echo "# P2, $(date '+%F %H:%M'): #10897 on the #10900 merge commit $MS (squash; its parent 7cae3b124a is the control above); JDK 21 and 25; MEASURE 0"
  for jdk in 21 25; do echo "stale10900-merge-$MS-jdk$jdk | 0 | 2 | 3 | 4,5 | bash $W/run.sh $d/arcadedb-lib $jdk merge-$MS-jdk$jdk"; done
  tail -n +$((n + 1)) "$Q"; } > "$Q.new" && [ "$(wc -l < "$Q.new")" -eq $((before + 3)) ] && mv "$Q.new" "$Q" && echo "inserted 2 line(s) after line $n"
