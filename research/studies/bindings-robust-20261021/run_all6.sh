#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
cd "$(dirname "$0")"; rm -f all6.done all6.progress
while [ ! -f all5.done ]; do sleep 5; done
s() { name=$1; ov=$2; shift 2; echo "== $name" >> all6.progress; OV=$ov timeout 600 "$@" > out/$name.log 2>&1; echo "exit $?" >> all6.progress; }
s p3d  pr391 ./run.sh p3d_jobject.py
s p4b  pr391 ./run.sh p4b_leakfix.py
s p5b  pr391 ./run.sh p5b_iso_count.py
s p5_orch2 pr391 python3 p5_readonly.py orch2
echo done > all6.done
