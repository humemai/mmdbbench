#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study is finished. Untimed dry run on cores 12-13 (no gates): create + verify both caches, then one run per arm; dry/wall.txt, dry/<arm>.txt, dry/DONE.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; mkdir -p dry; rm -f dry/DONE dry/wall.txt
s=$(date +%s.%N); CPUS=12,13 ./mkcache.sh > dry/mkcache.out 2>&1; echo "mkcache rc=$? wall_s $(python3 -c "print(round($(date +%s.%N)-$s,1))")" >> dry/wall.txt
for ARM in A B1 B2; do s=$(date +%s.%N); CPUS=12,13 ./run_one.sh $ARM > dry/$ARM.txt 2>&1; echo "$ARM wall_s $(python3 -c "print(round($(date +%s.%N)-$s,1))")" >> dry/wall.txt; done
touch dry/DONE
