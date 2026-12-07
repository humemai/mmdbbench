#!/usr/bin/env bash
# REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished.
# Whole container suite, sequential, one container at a time (<= 4 GB each), cores 8-13, arms d80 (GraalVM default) and h50 (-XX:MaximumHeapSizePercent=50). Resumable: a case whose log has its `container=` line is skipped.
# Start with: NEED_GB=6 JOB_MEM_GB=6 HEAVY_CPUS=8-13 ../../../tools/quiet_build.sh ./suite.sh
# Cases (the JVM study's p1-p4, ../../heap-default-robustness-20261022/suite.sh, with the pressure = size of the big result, no Java byte[] fill):
#   p1 info: max heap at -m 2g / 4g / 8g.  p2a/p2b: -m 2g, 1000 docs (192 KB each, 190 MB), hold 0 / 600 MB in Python.  p2c: -m 2g, 1400 docs.  p2d/p2e: -m 4g, 3000 docs (580 MB), hold 0 / 600 MB.
#   p3: two Python processes in one -m 4g container, 1000 docs each.  p4: 8 threads insert+query, -m 4g, 120 s.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; R=./run.sh
c() { local id=$1 mem=$2 arm=$3; shift 3; grep -q '^container=' "log/$arm.$id.log" 2> /dev/null && return 0; echo "$(date +%T) $arm $id"; "$R" "$id" "$mem" "$arm" "$@" > /dev/null 2>&1; }
for arm in d80 h50; do for m in 2g 4g 8g; do c p1-$m $m $arm --mode info --tag p1-$m; done; done
for rep in 1 2 3; do
  for arm in d80 h50; do
    [ $rep -le 2 ] && c p2a-r$rep 2g $arm --mode pressure --docs 1000 --tag p2a
    c p2b-r$rep 2g $arm --mode pressure --docs 1000 --hold-mb 600 --tag p2b
    c p2c-r$rep 2g $arm --mode pressure --docs 1400 --tag p2c
    c p2d-r$rep 4g $arm --mode pressure --docs 3000 --tag p2d
    [ $rep -le 2 ] && c p2e-r$rep 4g $arm --mode pressure --docs 3000 --hold-mb 600 --tag p2e
    [ $rep -le 2 ] && PROBE_CMD='$PY /h/probe_native.py --mode pressure --docs 1000 --tag A-p3 & $PY /h/probe_native.py --mode pressure --docs 1000 --tag B-p3 & wait' c p3-two-r$rep 4g $arm
  done
done
for arm in d80 h50; do c p4-conc 4g $arm --mode conc --threads 8 --dur 120 --tag p4; done
echo SUITE_DONE
