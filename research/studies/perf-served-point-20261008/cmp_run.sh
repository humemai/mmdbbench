#!/bin/bash
# cmp_run.sh IMG COMPACT TAG : fresh container, load data, interleaved rounds of lean/raw on key ops
IMG=$1; COMPACT=$2; TAG=$3
COMPACT=$COMPACT ./start_server.sh $IMG > out/start-$TAG.txt 2>&1
docker logs psp-arcadedb 2>&1 | grep -m1 "ArcadeDB Server v" >> out/start-$TAG.txt
docker exec psp-arcadedb java -version 2>&1 | head -2 >> out/start-$TAG.txt
taskset -c 4-7 ./uvpy.sh setup_data.py > out/setup-$TAG.txt 2>&1
for rep in 0 1 2 3 4; do for op in ping cy.noop cy.read1 sql.read1; do for r in lean raw; do
  echo "rep=$rep load=$(cut -d' ' -f1 /proc/loadavg) $(taskset -c 4-7 ./uvpy.sh py_probe.py $r $op 3000 2>&1 | tail -1)"
done; done; done > out/rounds-$TAG.txt
