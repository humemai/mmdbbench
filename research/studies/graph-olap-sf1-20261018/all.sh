#!/bin/bash
cd "$(dirname "$0")"
Q=lsqb_q1,lsqb_q2,lsqb_q3,lsqb_q5,lsqb_q8,triangles
./run.sh r2 25 load > out/load-r2.txt 2>&1
for L in main r2; do for P in gav nogav; do ./run.sh $L 25 run $P $Q > /dev/null 2>&1; done; done
echo done > out/all.done
