#!/usr/bin/env python3
"""Tabulate the LsqbQ9 outputs: per run file, phase and variant, the cold time, the timed runs' median, the answers
(all must agree with ref_q9.txt for q6/q9 and the validity reference for q5/q8), and the run's telemetry flags.

    summarize.py out/rec*-j25.txt ...  -> markdown tables on stdout
"""
import json
import re
import statistics
import sys
from collections import defaultdict

REF = {"p1000_m20000": {"q9": 1324639, "q6": 1380903, "q5": 110290, "q8": 54686},
       "p2000_m30000": {"q9": 7952866, "q6": 8334112},
       "pall_m30000": {"q9": 1120994930, "q6": 1174390566, "q5": 166691, "q8": 82662}}


def family(v):
    v = v.replace("profile:", "")
    if v.startswith("q6"):
        return "q6"
    if v.startswith("q5"):
        return "q5"
    if v.startswith("q8"):
        return "q8"
    return "q9"


rows = []
for path in sys.argv[1:]:
    txt = open(path).read()
    eng = re.search(r"RESULT engine \S+ build (\w{9})\w*, java (\S+?),", txt)
    data = re.search(r"data (\S+)", txt).group(1)
    hwp = path.replace(".txt", ".hw.json")
    try:
        hw = json.load(open(hwp))
    except OSError:
        hw = {}
    runs = defaultdict(list)
    cold = {}
    bad = []
    for m in re.finditer(r"^RESULT (\w+) (\S+)\s+(cold|run\d+)\s+([\d.]+) s answer (-?\d+)", txt, re.M):
        phase, v, kind, sec, ans = m.group(1), m.group(2), m.group(3), float(m.group(4)), int(m.group(5))
        ref = REF.get(data, {}).get(family(v))
        if ref is not None and ans != ref:
            bad.append(f"{phase}/{v}={ans}")
        if kind == "cold":
            cold[(phase, v)] = sec
        else:
            runs[(phase, v)].append(sec)
    rows.append((path, eng.group(1), eng.group(2), data, cold, runs, bad, hw))

for path, build, java, data, cold, runs, bad, hw in rows:
    print(f"\n### {path.split('/')[-1]}: build {build}, java {java}, data {data}")
    print(f"telemetry: power {hw.get('power_before')}/{hw.get('power_after')}, cores 6-7 mean "
          f"{hw.get('freq6_mean_mhz')}/{hw.get('freq7_mean_mhz')} MHz, pkg {hw.get('pkg_c_before')}-{hw.get('pkg_c_max')} C, "
          f"load {hw.get('load_before')}, throttle +{hw.get('core_thr_delta')}/+{hw.get('pkg_thr_delta')}, container mem stall "
          f"{hw.get('cg_mem_some_us')} us, host pswpin +{hw.get('pswpin_delta')}, slept {hw.get('slept')}, flags {hw.get('flags')}")
    print(f"answers: {'all equal the reference' if not bad else 'MISMATCH ' + ', '.join(bad)}")
    print("| phase | variant | cold s | median s (n) | min s |")
    print("|---|---|---|---|---|")
    for (phase, v), c in cold.items():
        r = runs.get((phase, v), [])
        med = f"{statistics.median(r):.4f} ({len(r)})" if r else "- (0)"
        mn = f"{min(r):.4f}" if r else "-"
        print(f"| {phase} | {v} | {c:.3f} | {med} | {mn} |")
