#!/usr/bin/env python3
"""Builds RESULT.md's digest table from the gate rows (results/arrow-gate*.jsonl in the worktree) and the 2026-10 reference rows
(results/runs_skeleton_laptop.csv, l4 ts100). Usage: make_result.py WORKTREE_EXPERIMENTS OUT.md"""
import csv, glob, json, os, sys
exp, out = sys.argv[1], sys.argv[2]
rows = []
for f in sorted(glob.glob(os.path.join(exp, "results", "arrow-gate*.jsonl"))):
    rows += [json.loads(l) for l in open(f) if l.strip()]
ref = {}
for r in csv.DictReader(open(os.path.join(exp, "results", "runs_skeleton_laptop.csv"))):
    if r["lane"] == "l4" and r["scale"] == "ts100" and r.get("instrument") == "2026-10":
        ref[r["backend"]] = r
last = {}
for i, r in enumerate(rows):
    last[(r["backend"], r["ts_utc"], i)] = r     # every row, in order: an error row has no digests and says why
lines = ["| engine | run (UTC) | points | query | headline path | headline digest | plain digest | 2026-10 digest | verdict |", "|---|---|---|---|---|---|---|---|---|"]
verdict = {}
for (b, _ts, _i), r in last.items():
    for q in ("q_high", "q_groupby"):
        typed = r.get(f"res_{q}_digest"); plain = r.get(f"{q}_plain_digest"); old = (ref.get(b) or {}).get(f"res_{q}_digest")
        path = r.get("read_path", "?")
        if plain is None:      # no plain read: the engine stays on its plain path under 2026-11
            plain = typed if r.get("rc") in (0, "0", None) and typed else None
            note = "n/a (plain path is the headline)" if typed else "no digest"
        else:
            note = plain
        if not typed:
            e = (r.get("error") or "?")
            v = "NO ROW (" + ("typed and plain digests differ" if "answer differently" in e else "heap OOM" if "OutOfMemory" in e else e.splitlines()[-1][:60]) + ")"
        else:
            ok = typed == (plain or typed) and (old is None or typed == old)
            v = "PASS" if ok else "FAIL"
        verdict[(b, q)] = v
        lines.append(f"| {b} | {r.get('ts_utc')} | {r.get('n_points', r.get('n_docs', '?'))} | {q} | {path} | {typed} | {note} | {old} | {v} |")
open(out, "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
