#!/usr/bin/env python3
"""Rows accounting of a landing rehearsal (G4, humemai/mmdbbench#78): rows in, kept and dropped by reason, from the rehearsal's own outputs, so a landing that loses rows shows it in
the PR body by script. Reads OUT/filtered/summary_*.json (the screen of each rows file), OUT/logs/merge_*.log (merge_campaign), OUT/baseline and the harness store, and the
dropped_rows.jsonl beside the store; writes OUT/accounting.json and prints a markdown section.   uv run --no-project python -I accounting.py OUT"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

out = Path(sys.argv[1])
res = out / "harness" / "benchmarks" / "experiments" / "results"
lines = lambda p: sum(1 for x in open(p, encoding="utf-8") if x.strip()) if Path(p).exists() else 0
acc = {"store_rows_before": lines(out / "baseline" / "results" / "runs.jsonl"), "store_rows_after": lines(res / "runs.jsonl"), "rows_files": []}
for sm in sorted((out / "filtered").glob("summary_*.json")):
    s = json.load(open(sm))
    i = sm.stem.split("_")[1]
    log = (out / "logs" / f"merge_{i}.log")
    txt = log.read_text(errors="replace") if log.exists() else ""
    pres = re.search(r"already present\s*:\s*(\d+) of (\d+)", txt)
    app = re.search(r"appended (\d+) rows", txt)
    acc["rows_files"].append({"file": s["rows_file"], "sha256": s["rows_sha256"], "screened_kept": s["rows_kept"], "cells_kept": len(s["cells_kept"]), "cells_held": len(s["cells_held"]),
                              "merge_incoming": int(pres.group(2)) if pres else None, "merge_already_present": int(pres.group(1)) if pres else None, "merge_appended": int(app.group(1)) if app else None})
d = res / "dropped_rows.jsonl"
recs = [json.loads(x) for x in open(d)] if d.exists() else []
acc["dropped_rows"] = {"count": len(recs), "by_reason": dict(collections.Counter(r["reason"] for r in recs)), "sha256": hashlib.sha256(d.read_bytes()).hexdigest() if d.exists() else None,
                       "differing_in_an_identity_field": sum(1 for r in recs if r.get("differs_from_kept_in"))}
(out / "accounting.json").write_text(json.dumps(acc, indent=1, sort_keys=True) + "\n")
print("## Rows accounting (G4)\n")
print(f"Store rows before the landing {acc['store_rows_before']}, after {acc['store_rows_after']}.\n")
print("| rows file | sha256 | kept by the screen | cells kept | cells held | incoming at the merge | already present | appended |\n|---|---|---|---|---|---|---|---|")
for f in acc["rows_files"]:
    print(f"| {f['file']} | {f['sha256'][:12]} | {f['screened_kept']} | {f['cells_kept']} | {f['cells_held']} | {f['merge_incoming']} | {f['merge_already_present']} | {f['merge_appended']} |")
dr = acc["dropped_rows"]
pend = out / "harness" / "benchmarks" / "experiments" / "roster_pending.json"
if not pend.exists():
    pend = out / "harness" / "experiments" / "roster_pending.json"
acc["pending_cells"] = json.load(open(pend)) if pend.exists() else []
(out / "accounting.json").write_text(json.dumps(acc, indent=1, sort_keys=True) + "\n")
if acc["pending_cells"]:
    print("\nPending cells (roster_pending.json, printed by the roster gate, not failures; each is refused as stale once it has a row):\n")
    for pc in acc["pending_cells"]:
        print(f"- `{pc['cell']}`: {pc['reason']} ({pc['ref']}; {pc['since']})")
print(f"\nRows the merge dropped: {dr['count']} {dr['by_reason'] or ''}; differing in an identity field (refused): {dr['differing_in_an_identity_field']}; dropped_rows.jsonl sha256 {dr['sha256']}.")
