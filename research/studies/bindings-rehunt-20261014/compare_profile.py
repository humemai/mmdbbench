"""Table of the 2026-04-20 profile report against the 2026-10-14 re-run (mean wall seconds per scenario, 3 runs each)."""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
old = json.load(open(os.path.join(here, "../../../../bindings/python/scripts/profile-python/profile-report-20260420-140105.json")))
new = json.load(open(os.path.join(here, "out/profile-report-20261014.json")))
o = {r["scenario"]: r["wall_summary_s"] for r in old["scenario_reports"]}
print("| Scenario | 2026-04-20 mean (s) | 2026-10-14 mean (s) | ratio | new min-max (s) |")
print("|---|---|---|---|---|")
for r in new["scenario_reports"]:
    a, b = o[r["scenario"]]["mean"], r["wall_summary_s"]
    print(f"| {r['scenario']} | {a:.3f} | {b['mean']:.3f} | {b['mean'] / a:.2f} | {b['min']:.3f}-{b['max']:.3f} |")
