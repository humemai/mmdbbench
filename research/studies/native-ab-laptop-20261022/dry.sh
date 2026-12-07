#!/usr/bin/env bash
# REMOVE WHEN: the native-ab-laptop study is finished. Untimed dry run of both arms (no gates; no timed claims): CPUS from the environment (default 14,15), dry/A.txt B.txt, full logs dry/{A,B}.<workload>.log,
# dry/wall.txt, dry/chk.diff (raw answers must be identical across the arms); dry/DONE at the end. Run it through quiet_build: NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 tools/quiet_build.sh ./dry.sh
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; mkdir -p dry; rm -f dry/DONE dry/wall.txt
for ARM in A B; do s=$(date +%s.%N); CPUS=${CPUS:-14,15} GATE=0 RAW=dry ./run_one.sh $ARM > dry/$ARM.txt 2>&1; e=$(date +%s.%N); echo "$ARM wall_s $(python3 -c "print(round($e-$s,1))")" >> dry/wall.txt; done
grep -a "^CHK " dry/A.txt > dry/A.chk; grep -a "^CHK " dry/B.txt > dry/B.chk; diff dry/A.chk dry/B.chk > dry/chk.diff; echo "chk diff rc=$?" >> dry/wall.txt
touch dry/DONE
