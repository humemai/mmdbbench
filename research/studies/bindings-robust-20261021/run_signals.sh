#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
cd "$(dirname "$0")"; rm -f logs/*
python3 p1b_signals.py sigint 18 11 > sigint.out 2>&1
python3 p1b_signals.py kill9 24 5 > kill9.out 2>&1
echo ALLDONE > signals.done
