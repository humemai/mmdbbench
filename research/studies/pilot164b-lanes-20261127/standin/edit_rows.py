#!/usr/bin/env python3
"""edit_rows.py STUDY shift|throttle|drop UNIT_SUBSTRING VALUE: edits target rows of a stand-in study folder to build a scenario of the rehearsal. Never for real rows:
it refuses a row without test_hooks."""
import glob
import json
import os
import sys

study, what, match, value = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
changed = 0
for f in sorted(glob.glob(os.path.join(study, "*", "rows.jsonl"))):
    if os.path.basename(os.path.dirname(f)).startswith("m-"):
        continue
    rows = [json.loads(x) for x in open(f) if x.strip()]
    for r in rows:
        if match in r["unit"] and r["role"] == "target" and r["status"] == "ok" and not (what == "drop" and changed >= value):
            assert r["test_hooks"], "not a stand-in row"
            if what == "shift":
                r["figure"] *= value
            elif what == "throttle":
                r["throttle_ms"] = int(value)
            else:
                r["status"] = "failed"
                r["reason"] = "dropped by the rehearsal"
            changed += 1
    with open(f, "w") as fh:
        fh.writelines(json.dumps(r, sort_keys=True) + "\n" for r in rows)
assert changed, "nothing matched " + match
print(f"edit_rows: {what} on {changed} rows matching {match}")
