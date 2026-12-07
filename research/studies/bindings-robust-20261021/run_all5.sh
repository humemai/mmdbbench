#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Third pass: probes that need explicit transactions around writes (the bindings have no autocommit), after run_all4.sh.
cd "$(dirname "$0")"; rm -f all5.done all5.progress
while [ ! -f all4.done ]; do sleep 5; done
s() { name=$1; ov=$2; shift 2; echo "== $name" >> all5.progress; OV=$ov timeout 900 "$@" > out/$name.log 2>&1; echo "exit $?" >> all5.progress; }
for c in exc bulk reentrant async close leak; do s p4_$c pr391 ./run.sh p4_events.py $c; done
s p5_inproc pr391 ./run.sh p5_readonly.py inproc
s p5_iso    pr391 ./run.sh p5_readonly.py iso
s p1e_big   pr390 ./run.sh p1e_rss.py child arrow 100000 6000 6000
s p3d      pr391 ./run.sh p3d_jobject.py
s p5_orch2  pr391 python3 p5_readonly.py orch2
echo done > all5.done
