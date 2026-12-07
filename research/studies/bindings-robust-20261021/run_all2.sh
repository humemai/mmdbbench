#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# One probe at a time (one JVM at a time), full log in out/NAME.log. OV selects the overlay (pr390 for 1/2, pr391 for 3/4/5).
cd "$(dirname "$0")"; rm -f all2.done
s() { name=$1; ov=$2; shift 2; echo "== $name" >> all2.progress; OV=$ov timeout 900 "$@" > out/$name.log 2>&1; echo "exit $?" >> all2.progress; }
rm -f all2.progress
s p1d  pr390 ./run.sh p1d_reader.py
s p1f  pr390 ./run.sh p1f_fidelity.py
s p2a  pr390 ./run.sh p2a_materialize.py
s p1e  pr390 python3 p1e_rss.py
s p2c  pr390 python3 p2c_rss.py
for c in exc sigint threads reentrant leak twodb race; do s p3_$c pr391 ./run.sh p3_functions.py $c; done
for c in exc bulk reentrant async close leak; do s p4_$c pr391 ./run.sh p4_events.py $c; done
s p5_inproc pr391 ./run.sh p5_readonly.py inproc
s p5_iso    pr391 ./run.sh p5_readonly.py iso
s p5_orch   pr391 python3 p5_readonly.py orch
s p5_killed pr391 python3 p5_readonly.py killed
echo done > all2.done
