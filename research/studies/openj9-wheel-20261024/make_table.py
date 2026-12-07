#!/usr/bin/env python3
"""make_table.py RESULTS_TSV [PYTEST_OUT_DIR] : markdown tables from run_all.sh's results.tsv (median [min-max] over reps, per arm) and the tests_subset.sh summaries.
Arms: T Temurin wheel, S Semeru wheel, C Semeru + shared class cache, N native wheel. Untimed-indicative: no speed claim is made from these figures."""
import sys, os, re, statistics as st
from collections import OrderedDict
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1]) if l.strip()]
ARMS = [("T", "Temurin 25 (JVM wheel)"), ("S", "Semeru 25 / OpenJ9"), ("C", "Semeru + shared class cache"), ("N", "native wheel dev1")]
data = OrderedDict(); vms = {}
for rep, arm, wl, name, val, unit, vm in rows:
    data.setdefault((name, unit), {}).setdefault(arm, []).append(float(val)); vms.setdefault(arm, set()).add(vm)
def cell(v):
    if not v: return "n/a"
    f = lambda x: f"{x:.4g}" if abs(x) < 1000 else f"{x:.0f}"
    return f"{f(st.median(v))} [{f(min(v))}-{f(max(v))}] (n={len(v)})"
out = ["| metric | unit | " + " | ".join(a[1] for a in ARMS) + " |", "|---|---|" + "---|" * len(ARMS)]
for (name, unit), per in data.items(): out.append(f"| {name} | {unit} | " + " | ".join(cell(per.get(a[0])) for a in ARMS) + " |")
out += ["", "VM string read inside each process (java.vm.name + version, or the native isolate diag):", ""]
for a, label in ARMS: out.append(f"- {a} {label}: " + ", ".join(sorted(vms.get(a, {"none"}))))
if len(sys.argv) > 2:
    out += ["", "Bindings tests subset (tests_subset.sh), last line of pytest per arm:", ""]
    for arm in ("temurin", "semeru"):
        p = os.path.join(sys.argv[2], arm + ".pytest")
        last = [l for l in open(p, errors="replace").read().splitlines() if re.search(r"\d+ (passed|failed|error)", l)][-1:] if os.path.exists(p) else ["not run"]
        out.append(f"- {arm}: {last[0] if last else 'no summary line'}")
print("\n".join(out))
