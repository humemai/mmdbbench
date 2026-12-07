#!/usr/bin/env python3
"""s_judge.py <claim folder>: the reading of one solo claim under README addendum 2 of 2026-11-26. Run on the host that holds the folder. Read only."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), ".."))
from cell_driver import evidence_problems  # noqa: E402
from hold_check import problems as hold_problems  # noqa: E402

out = os.path.abspath(sys.argv[1])
ev = json.load(open(os.path.join(out, "lane-evidence.json")))
rows = [json.loads(x) for x in open(os.path.join(out, "lane-samples.jsonl")) if x.strip()]
last = [x for x in open(os.path.join(out, "SUMMARY.txt")).read().splitlines() if x.startswith("RESULT")]
ok = bool(last) and (last[-1].startswith("RESULT PASS") or " fail=0 " in last[-1] + " ")  # censored timeouts alone are a valid result (plan section 9, item 4)
bad = [] if ok and not os.path.exists(os.path.join(out, "REFUSED.txt")) else [f"SUMMARY: {last[-1] if last else 'no RESULT line'}"]
for sev, text in evidence_problems(dict(ev, host_lane_mode=None, foreign_cpu_max=None), "s", {"solo"}):
    if sev == "REFUSE":
        bad.append(text)
t0 = rows[0]["t"]
later = [r for r in rows if r["t"] - t0 > 60]
over = [(round(r["t"] - t0), r["foreign_cpu"]) for r in rows if (r.get("foreign_cpu") or 0) > 0.25]
share = sum(t > 60 for t, _ in over) / max(1, len(later))
if not later or share > 0.005:
    bad.append(f"foreign CPU: {share * 100:.2f} percent of {len(later)} samples after 60 s are over 0.25 cores (limit 0.5)")
print(f"samples {len(rows)}, over 0.25 at second: {over[:12]}{' ...' if len(over) > 12 else ''}, max {ev.get('foreign_cpu_max')}, throttle_ms {ev.get('throttle_ms')} of {ev.get('sampled_s')} s")
n_rows, n_wrong, hold_bad = hold_problems([os.path.join(out, "results")])   # every row at 10 us held (humemai/mmdbbench#114)
if hold_bad:
    bad.append(f"idle hold: {n_wrong} of {n_rows} rows are not at 10 us held; first: {hold_bad[0]}")
print(f"idle hold: {n_rows} rows read, {n_wrong} not at 10 us held")
for t in bad:
    print("BAD", t)
print("OK" if not bad else "verdict BAD")
sys.exit(2 if bad else 0)
