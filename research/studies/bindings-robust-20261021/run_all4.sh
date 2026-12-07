#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
cd "$(dirname "$0")"; rm -f all4.done all4.progress
while [ ! -f all3.done ]; do sleep 5; done
s() { name=$1; ov=$2; shift 2; echo "== $name" >> all4.progress; OV=$ov timeout 900 "$@" > out/$name.log 2>&1; echo "exit $?" >> all4.progress; }
s p3b pr391 ./run.sh p3b_leak2.py
s p3c pr391 ./run.sh p3c_ret.py
echo done > all4.done
