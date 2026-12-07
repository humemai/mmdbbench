#!/usr/bin/env bash
# phase 8 vector job (one quiet_build job, NEED_GB=4): load / build / 1,000 searches at 100k vectors, JPype vs img1 vs image c (the img2 fix), alternating, 2 reps.
H=$(cd "$(dirname "$0")" && pwd); cd $H
P=$HOME/build-scratch/native-lib/p8perf; IMG1=$HOME/build-scratch/native-lib/p7perf/img1/libarcadedb.so
for r in 1 2; do
  if [ $r = 1 ]; then o="jpype img1 c"; else o="c img1 jpype"; fi
  for t in $o; do case $t in jpype) bash vc8.sh jpype-r$r jpype - ;; img1) bash vc8.sh img1-r$r native $IMG1 ;; c) bash vc8.sh c-r$r native $P/c/libarcadedb.so ;; esac; done
done
exit 0
