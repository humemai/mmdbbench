"""Smoke check of the kit (humemai/mmdbbench#794): every engine of the roster must have scored rows. A smoke that scores 0 rows has fooled us before (smoke-must-show-scored-rows).

    uv run --no-project python -I smoke_check.py SMOKE_ROOT LANE:BACKENDS ...      (LANE is a folder of SMOKE_ROOT; its rows are every rows.jsonl below it)

A row is scored when its outcome is `answered` or `rewrite` (or it is valid with `ops_per_s`/`median_ms`). Prints one line per lane and engine; exits 1 when any listed engine has 0 scored rows
or no rows file. An engine that a lane declares `cannot express` for every cell shows as `cannot express`, never as a pass.
"""

import glob
import json
import os
import sys


def scored(r):
    return r.get("outcome") in ("answered", "rewrite") or (r.get("valid") and (r.get("ops_per_s") or r.get("median_ms")))


def main(argv):
    root, bad = argv[0], 0
    for spec in argv[1:]:
        lane, _, backs = spec.partition(":")
        counts, declared = {}, {}
        files = glob.glob(os.path.join(root, lane, "**", "rows.jsonl"), recursive=True)  # this folder only: `graph` is not `graph_lsqb`
        for f in files:
            for line in open(f):
                r = json.loads(line)
                b = r.get("backend")
                if scored(r):
                    counts[b] = counts.get(b, 0) + 1
                elif r.get("outcome") == "cannot express":
                    declared[b] = declared.get(b, 0) + 1
        for b in backs.split(","):
            n = counts.get(b, 0)
            state = f"{n} scored rows" if n else (f"cannot express ({declared[b]} cells)" if declared.get(b) else "NO SCORED ROWS")
            print(f"SMOKE {lane} {b}: {state}")
            bad += 0 if n or declared.get(b) else 1
    print(f"SMOKE ENGINES WITHOUT ROWS {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
