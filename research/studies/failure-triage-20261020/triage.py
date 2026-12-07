#!/usr/bin/env python3
"""REMOVE WHEN: the 2026-10-20 failure triage is decided (DECISIONS). Groups the pass-1 rows of runs_page_d36b4ca3a.jsonl (read-only copy) that carry
an error, by lane / arm / scale, with the error's first line, and classifies the cause: our cell cap, an engine's own limit or timeout, harness/infra."""
import json, re, sys, collections
rows = [json.loads(l) for l in open(sys.argv[1])]
def cls(e):
    s = e.lower()
    if re.search(r"timeout_after_\d+s", s): return "OUR-CELL-CAP"
    if any(k in s for k in ("increase the timeout", "storage.access_timeout", "query timeout", "transaction timed out", "timed out", "deadline", "max_", "limit exceeded", "too large", "exceeds", "out of memory", "oom", "heap space", "memory limit")): return "ENGINE-LIMIT?"
    if any(k in s for k in ("connect", "server_not_ready", "can not get logs", "docker", "connection refused", "broken pipe", "websocket")): return "HARNESS/INFRA?"
    return "OTHER"
g = collections.defaultdict(list)
for r in rows:
    e = r.get("error")
    if not e: continue
    first = str(e).strip().splitlines()[-1][:200] if "Traceback" in str(e) else str(e).strip().splitlines()[0][:200]
    g[(r.get("lane"), r.get("backend_arm") or r.get("backend"), r.get("scale"))].append((r.get("rep"), first, r.get("timeout_phase_hint")))
print(f"rows {len(rows)}, rows with an error {sum(len(v) for v in g.values())}, cells {len(g)}")
for k in sorted(g, key=lambda k: (str(k[2]), str(k[0]), str(k[1]))):
    errs = g[k]; c = collections.Counter(cls(x[1]) for x in errs)
    print(f"{k[2]:>8} {k[0]:<6} {k[1]:<40} reps {sorted(set(str(x[0]) for x in errs))} {dict(c)}\n           {errs[0][1][:170]}  phase={errs[0][2]}")
