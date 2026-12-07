#!/usr/bin/env bash
# After verify-8748.sh: the map-form SET (not folded by #8748) on both builds, JDK 25.
cd "$(dirname "$0")"
end=$(( $(date +%s) + 10800 ))
until grep -q "^done" verify-8748.log 2>/dev/null; do [ $(date +%s) -gt $end ] && { echo deadline > setmap-8748.done; exit 1; }; sleep 30; done
for b in 2fa02b3dde e02e86f938; do
  MODES="cypher-merge-setmap cypher-create-setmap" ./run.sh arcadedb-snap:$b 25 > setmap-$b-jdk25.txt 2>&1
done
echo done > setmap-8748.done
