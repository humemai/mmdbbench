#!/usr/bin/env python3
"""noisecheck.py: for every file compare_sweep.py reports as DIFFERS and classify.py calls noise, strip all numbers and hex ids from the changed lines; print the files whose changed lines still differ (so a real change hidden under a noise rule shows up)."""
import re, classify
t = open('compare-raw.txt').read()
for b in re.split(r'^(?=DIFFERS )', t, flags=re.M):
    if not b.startswith('DIFFERS'): continue
    lines = b.split('\n'); name = lines[0].split()[1]
    cls, _ = classify.classify(name)
    if cls != "noise": continue
    f = lambda l: re.sub(r'[0-9a-f]{6,}|\d+(\.\d+)?', '#', l[5:])
    minus = [f(l) for l in lines if l.startswith('    -') and not l.startswith('    --- ')]
    plus = [f(l) for l in lines if l.startswith('    +') and not l.startswith('    +++ ')]
    if sorted(minus) != sorted(plus): print(name, len(minus), len(plus))
