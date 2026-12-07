#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. gc-run.sh: GroupCommit.java for each flush level, with and without the group commit, 8 and 16 threads, JDK 25 then 21 (one run.sh call per arm).
cd "$(dirname "$0")"
for J in 25 21; do for fl in 1 2 0; do for g in true false; do for th in 8 16; do
  [ "$fl" = 0 ] && [ "$g" = true ] && continue
  ./run.sh 2eed9d4a93 $J GroupCommit $g $fl $th 300 > /dev/null; cp out/GroupCommit-2eed9d4a93-$J.txt out/GroupCommit-$J-g$g-f$fl-t$th.txt; grep -a "^RESULT\|UNEXP" out/GroupCommit-$J-g$g-f$fl-t$th.txt | head -3 >> out/GroupCommit-summary.txt
done; done; done; done
echo DONE >> out/GroupCommit-summary.txt
