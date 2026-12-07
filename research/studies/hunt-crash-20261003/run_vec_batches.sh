#!/usr/bin/env bash
cd "$(dirname "$0")"
D=out/repro2
mkdir -p $D
run() { L=$1; J=$2; M=$3; N=$4; KEEP=$D/vec-$L-$J-$M-$N.raw LINES_MAX=0 probes/runrepro.sh VectorMissingAfterConcurrentLoad.java $L $J $M 30 > /dev/null 2>&1; grep -E "^(engine|before|after|commits)" $D/vec-$L-$J-$M-$N.raw > $D/vec-$L-$J-$M-$N.txt; }
(run b22b 25 compact 1 & run b22b 25 compact 2 & run b22b 25 compact 3 & wait)
(run b22b 21 compact 1 & run b22b 21 compact 2 & run b22b 21 compact 3 & wait)
(run cecb 25 compact 1 & run 2691 25 compact 1 & run 2691 25 compact 2 & run oct 25 compact 1 & wait)
(run b22b 25 plain 1 & run b22b 21 plain 1 & wait)
echo BATCHES DONE > $D/DONE
