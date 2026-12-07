#!/usr/bin/env bash
# REMOVE WHEN: the native-ab study is finished. Untimed dry run of both arms on cores 12-13 (no gates): dry/A.txt B.txt, full logs dry/{A,B}.<workload>.log, dry/wall.txt, dry/chk.diff; dry/DONE at the end.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; mkdir -p dry; rm -f dry/DONE
for ARM in A B; do s=$(date +%s.%N); CPUS=12,13 GATE=0 RAW=dry ./run_one.sh $ARM > dry/$ARM.txt 2>&1; e=$(date +%s.%N); echo "$ARM wall_s $(python3 -c "print(round($e-$s,1))")" >> dry/wall.txt; done
grep -a "^CHK " dry/A.txt > dry/A.chk; grep -a "^CHK " dry/B.txt > dry/B.chk; diff dry/A.chk dry/B.chk > dry/chk.diff; echo "chk diff rc=$?" >> dry/wall.txt
touch dry/DONE
