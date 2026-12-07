#!/usr/bin/env bash
# Whole probe suite, sequential, one container at a time on cores 12-15. Start with: ../../tools/quiet_build.sh ./suite.sh
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; R=./run.sh
# probe 1 (p1-*) ran in run 1 and is unaffected by the tmpfs mistake
# probe 2: -m 2g; default (1024m heap) vs explicit 75% (1536m); Java heap filled to 85% of its cap, then a query that needs heap; with and without 600 MB held by Python
$R p2-def-hold0   2g --mode pressure --fill 0.85 --hold-mb 0   --tag p2-def-hold0
$R p2-def-hold600 2g --mode pressure --fill 0.85 --hold-mb 600 --tag p2-def-hold600
$R p2-75-hold0    2g --mode pressure --fill 0.85 --hold-mb 0   --heap 1536m --tag p2-75-hold0
$R p2-75-hold600  2g --mode pressure --fill 0.85 --hold-mb 600 --heap 1536m --tag p2-75-hold600
# probe 3: two Python processes in one container
PROBE_CMD='$PY /h/probe.py --mode pressure --docs 300 --fill 0.85 --tag A-def & $PY /h/probe.py --mode pressure --docs 300 --fill 0.85 --tag B-def & wait' $R p3-two-def-4g 4g
PROBE_CMD='$PY /h/probe.py --mode pressure --docs 300 --fill 0.85 --heap 1536m --tag A-1536 & $PY /h/probe.py --mode pressure --docs 300 --fill 0.85 --heap 1536m --tag B-1536 & wait' $R p3-two-1536-4g 4g
$R p3-one-def-4g 4g --mode pressure --docs 300 --fill 0.85 --tag p3-one-def
# probe 4: 8 threads, 2 minutes, -m 4g, default heap
$R p4-conc-4g 4g --mode conc --threads 8 --dur 120 --tag p4
echo SUITE_DONE
