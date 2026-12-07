#!/usr/bin/env python3
"""l3d_rows.py: keep the l3d lane rows of rows files (one JSON row per line). The landing overlays ONLY the dense lane's rows on the corrected round 2 store, so every source file is
cut to the lane BEFORE the four-arm merge, and the merge's gates (G2) see only rows of the lane being landed.

  l3d_rows.py --out OUT.jsonl [--supersede-errors LOG.tsv] SOURCE...

--supersede-errors: an ERROR row whose key (engine_backend, run_id, arm) also has a CLEAN row in any source is left out and listed in LOG.tsv (run_id, ts, error, the file). This is the
merge's own rule (a clean row beats an error row of the same key) applied before the merge, because an error row that failed before the client was stamped carries no
arcadedb_http_client and G2 reads the difference to the catch-up's clean row as an identity drop and refuses (the catch-up exists to replace exactly those rows, DECISIONS #263). A clean row is
never dropped here, and G2 still sees every clean-against-clean pair.
"""
import argparse, json, sys

def key(r):
    arm = "nogav" if (r.get("gav") is False or str(r.get("gav")) == "False" or r.get("backend_arm") == "nogav") else ""
    return (r.get("engine_backend"), r.get("run_id"), arm)

def clean(r):
    return not r.get("error") and str(r.get("rc") if r.get("rc") not in (None, "") else 0) in ("0", "0.0")

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--lane", default="l3d"); ap.add_argument("--supersede-errors", metavar="LOG.tsv")
ap.add_argument("sources", nargs="+")
a = ap.parse_args()
per = []
for src in a.sources:
    rows, other = [], 0
    for line in open(src, errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("lane") == a.lane:
            rows.append(r)
        else:
            other += 1
    per.append((src, rows, other))
clean_keys = {key(r) for _s, rows, _o in per for r in rows if clean(r)} if a.supersede_errors else set()
kept = 0
log = []
with open(a.out, "w") as out:
    for src, rows, other in per:
        k = 0
        for r in rows:
            if a.supersede_errors and not clean(r) and key(r) in clean_keys:
                log.append((r.get("run_id"), r.get("ts_utc"), str(r.get("error"))[:90].replace("\n", " ").replace("\t", " "), src))
                continue
            out.write(json.dumps(r) + "\n"); k += 1
        print(f"{k:6d} {a.lane} rows kept, {other:6d} of other lanes left out: {src}", file=sys.stderr)
        kept += k
if a.supersede_errors:
    open(a.supersede_errors, "a").write("".join("\t".join(map(str, t)) + "\n" for t in log))
    print(f"{len(log)} error row(s) superseded by a clean row of the same key (listed in {a.supersede_errors})", file=sys.stderr)
print(f"{kept} {a.lane} rows -> {a.out}", file=sys.stderr)
