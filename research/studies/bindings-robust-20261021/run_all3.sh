#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Second pass: the probes that failed for harness reasons in run_all2.sh, plus the extras. One JVM at a time.
cd "$(dirname "$0")"; rm -f all3.done all3.progress
s() { name=$1; ov=$2; shift 2; echo "== $name" >> all3.progress; OV=$ov timeout 900 "$@" > out/$name.log 2>&1; echo "exit $?" >> all3.progress; }
s p1d  pr390 ./run.sh p1d_reader.py
s p1g  pr390 ./run.sh p1g_extra.py
for c in exc sigint threads reentrant leak twodb race; do s p3_$c pr391 ./run.sh p3_functions.py $c; done
for c in exc bulk reentrant async close leak; do s p4_$c pr391 ./run.sh p4_events.py $c; done
s p5_inproc pr391 ./run.sh p5_readonly.py inproc
s p5_iso    pr391 ./run.sh p5_readonly.py iso
s p5_orch   pr391 python3 p5_readonly.py orch
s p5_killed pr391 python3 p5_readonly.py killed
echo done > all3.done
