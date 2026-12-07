#!/bin/bash
# interleaved rounds; round 0 discarded
for rep in 0 1 2 3 4 5; do
 for op in ping cy.noop cy.read1 cy.lit sql.read1 sql.lit; do
  for r in lean raw rawjson; do
   echo "rep=$rep load=$(cut -d' ' -f1 /proc/loadavg) $(taskset -c 4-7 ./uvpy.sh py_probe.py $r $op 3000 2>&1 | tail -1)"
  done
 done
done
