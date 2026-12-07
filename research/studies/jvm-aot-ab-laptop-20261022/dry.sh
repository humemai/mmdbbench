#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab-laptop study is finished. Untimed dry run (no gates; no timed claims): create + verify both caches into a SCRATCH cache dir (not the study's), then one run per arm; dry/wall.txt, dry/<arm>.txt, dry/DONE.
# CPUS default 14,15. Run it through quiet_build: NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 tools/quiet_build.sh ./dry.sh
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; mkdir -p dry; rm -f dry/DONE dry/wall.txt; export CPUS=${CPUS:-14,15} CACHE_DIR=$HOME/build-scratch/aot-ab-laptop-dry
s=$(date +%s.%N); ./mkcache.sh > dry/mkcache.out 2>&1; echo "mkcache rc=$? wall_s $(python3 -c "print(round($(date +%s.%N)-$s,1))")" >> dry/wall.txt
for ARM in A B1 B2; do s=$(date +%s.%N); GATE=0 ./run_one.sh $ARM > dry/$ARM.txt 2>&1; echo "$ARM wall_s $(python3 -c "print(round($(date +%s.%N)-$s,1))")" >> dry/wall.txt; done
touch dry/DONE
